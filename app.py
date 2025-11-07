from flask import Flask, render_template, request, jsonify, make_response, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os
import math
from fpdf import FPDF
from openpyxl import Workbook
import io
import logging
from decimal import Decimal, ROUND_HALF_UP

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Flask app with correct template and static folders
app = Flask(__name__, 
            template_folder='templates',
            static_folder='static')

# Configuration
class Config:
    # Database Configuration
    # Set USE_MYSQL=true in environment to use MySQL, otherwise uses SQLite
    USE_MYSQL = os.environ.get('USE_MYSQL', 'false').lower() == 'true'
    
    if USE_MYSQL:
        # MySQL Configuration
        MYSQL_HOST = os.environ.get('MYSQL_HOST', 'localhost')
        MYSQL_PORT = os.environ.get('MYSQL_PORT', '3306')
        MYSQL_USER = os.environ.get('MYSQL_USER', 'root')
        MYSQL_PASSWORD = os.environ.get('MYSQL_PASSWORD', '')
        MYSQL_DB = os.environ.get('MYSQL_DB', 'loan_calculator')
        
        SQLALCHEMY_DATABASE_URI = f'mysql+pymysql://{MYSQL_USER}:{MYSQL_PASSWORD}@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DB}'
        SQLALCHEMY_ENGINE_OPTIONS = {
            'pool_recycle': 280,
            'pool_pre_ping': True,
            'pool_size': 10,
            'max_overflow': 20
        }
    else:
        # SQLite Configuration (default)
        SQLALCHEMY_DATABASE_URI = 'sqlite:///loan_calculator.db'
        SQLALCHEMY_ENGINE_OPTIONS = {}
    
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'

app.config.from_object(Config)
db = SQLAlchemy(app)

# Initialize Flask-Login
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please log in to access this page.'

# Database Models
class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    calculations = db.relationship('LoanCalculation', backref='user', lazy='dynamic')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

class LoanCalculation(db.Model):
    __tablename__ = 'loan_calculations'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    loan_amount = db.Column(db.Numeric(15, 2), nullable=False)
    interest_rate = db.Column(db.Numeric(5, 2), nullable=False)
    term_months = db.Column(db.Integer, nullable=False)
    monthly_payment = db.Column(db.Numeric(15, 2), nullable=False)
    total_interest = db.Column(db.Numeric(15, 2), nullable=False)
    total_payment = db.Column(db.Numeric(15, 2), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    def to_dict(self):
        return {
            'id': self.id,
            'loan_amount': float(self.loan_amount),
            'interest_rate': float(self.interest_rate),
            'term_months': self.term_months,
            'monthly_payment': float(self.monthly_payment),
            'total_interest': float(self.total_interest),
            'total_payment': float(self.total_payment),
            'created_at': self.created_at.isoformat()
        }

# Helper Functions
def round_currency(value):
    return Decimal(str(value)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)

def calculate_monthly_payment(principal, annual_rate, term_months):
    if annual_rate > 0:
        monthly_rate = Decimal(str(annual_rate)) / Decimal('1200')
        if (1 + monthly_rate) ** term_months == 1:
            return principal / term_months
        return (principal * monthly_rate * (1 + monthly_rate) ** term_months) / ((1 + monthly_rate) ** term_months - 1)
    return principal / term_months

def generate_amortization_schedule(principal, monthly_payment, annual_rate, term_months):
    monthly_rate = Decimal(str(annual_rate)) / Decimal('1200')
    balance = Decimal(str(principal))
    schedule = []
    
    for month in range(1, term_months + 1):
        interest_payment = balance * monthly_rate
        principal_payment = Decimal(str(monthly_payment)) - interest_payment
        balance -= principal_payment
        
        if balance < Decimal('0.01'):
            balance = Decimal('0')
        
        schedule.append({
            'month': month,
            'payment': float(round_currency(monthly_payment)),
            'principal': float(round_currency(principal_payment)),
            'interest': float(round_currency(interest_payment)),
            'balance': float(round_currency(max(Decimal('0'), balance)))
        })
    
    return schedule

# Error Handlers
class InvalidUsage(Exception):
    status_code = 400

    def __init__(self, message, status_code=None, payload=None):
        super().__init__()
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        self.payload = payload

    def to_dict(self):
        rv = dict(self.payload or ())
        rv['message'] = self.message
        return rv

@app.errorhandler(InvalidUsage)
def handle_invalid_usage(error):
    response = jsonify(error.to_dict())
    response.status_code = error.status_code
    return response

# Routes
@app.route('/')
def home():
    return render_template('calculator.html')

@app.route('/basic')
def basic_calculator():
    return render_template('basic.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for('home'))
    
    if request.method == 'POST':
        data = request.form
        username = data.get('username', '').strip()
        email = data.get('email', '').strip()
        password = data.get('password', '')
        confirm_password = data.get('confirm_password', '')
        
        # Validation
        if not username or not email or not password:
            flash('All fields are required.', 'error')
            return render_template('signup.html')
        
        if len(username) < 3:
            flash('Username must be at least 3 characters long.', 'error')
            return render_template('signup.html')
        
        if len(password) < 6:
            flash('Password must be at least 6 characters long.', 'error')
            return render_template('signup.html')
        
        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return render_template('signup.html')
        
        # Check if user already exists
        if User.query.filter_by(username=username).first():
            flash('Username already exists. Please choose another.', 'error')
            return render_template('signup.html')
        
        if User.query.filter_by(email=email).first():
            flash('Email already registered. Please use another or log in.', 'error')
            return render_template('signup.html')
        
        # Create new user
        try:
            user = User(username=username, email=email)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            
            flash('Account created successfully! Please log in.', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            db.session.rollback()
            logger.error(f"Error creating user: {str(e)}")
            flash('An error occurred. Please try again.', 'error')
            return render_template('signup.html')
    
    return render_template('signup.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('home'))
    
    if request.method == 'POST':
        data = request.form
        username = data.get('username', '').strip()
        password = data.get('password', '')
        
        if not username or not password:
            flash('Please enter both username and password.', 'error')
            return render_template('login.html')
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            login_user(user, remember=data.get('remember', False))
            flash(f'Welcome back, {user.username}!', 'success')
            
            # Redirect to next page or home
            next_page = request.args.get('next')
            if next_page:
                return redirect(next_page)
            return redirect(url_for('home'))
        else:
            flash('Invalid username or password.', 'error')
            return render_template('login.html')
    
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'success')
    return redirect(url_for('login'))

@app.route('/api/calculate', methods=['POST'])
def calculate_loan():
    try:
        data = request.get_json() or {}
        
        # Input validation
        required_fields = ['loanAmount', 'interestRate', 'term']
        if not all(field in data for field in required_fields):
            raise InvalidUsage('Missing required fields', status_code=400)
        
        try:
            loan_amount = Decimal(str(data['loanAmount']))
            interest_rate = Decimal(str(data['interestRate']))
            term = int(data['term'])
            term_type = data.get('termType', 'months').lower()
            
            if term_type not in ['months', 'years']:
                raise ValueError('termType must be either "months" or "years"')
                
        except (ValueError, TypeError) as e:
            raise InvalidUsage(f'Invalid input data: {str(e)}', status_code=400)
        
        if loan_amount <= 0 or interest_rate < 0 or term <= 0:
            raise InvalidUsage('Loan amount, interest rate, and term must be positive numbers', status_code=400)
        
        term_months = term * 12 if term_type == 'years' else term
        monthly_payment = calculate_monthly_payment(loan_amount, interest_rate, term_months)
        total_payment = monthly_payment * term_months
        total_interest = total_payment - loan_amount
        
        # Save to database
        try:
            calculation = LoanCalculation(
                user_id=current_user.id if current_user.is_authenticated else None,
                loan_amount=loan_amount,
                interest_rate=interest_rate,
                term_months=term_months,
                monthly_payment=monthly_payment,
                total_interest=total_interest,
                total_payment=total_payment
            )
            db.session.add(calculation)
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            logger.error(f"Database error: {str(e)}")
            raise InvalidUsage('Failed to save calculation', status_code=500)
        
        # Generate amortization schedule
        schedule = generate_amortization_schedule(
            loan_amount, 
            float(monthly_payment), 
            float(interest_rate), 
            term_months
        )
        
        return jsonify({
            'success': True,
            'monthly_payment': float(round_currency(monthly_payment)),
            'total_interest': float(round_currency(total_interest)),
            'total_payment': float(round_currency(total_payment)),
            'schedule': schedule,
            'calculation_id': calculation.id
        })
        
    except InvalidUsage:
        raise
    except Exception as e:
        logger.exception("Unexpected error in calculate_loan")
        raise InvalidUsage('An unexpected error occurred', status_code=500)

@app.route('/api/export/pdf', methods=['POST'])
def export_pdf():
    try:
        data = request.get_json() or {}
        schedule = data.get('schedule', [])
        
        if not schedule:
            raise InvalidUsage('No schedule data provided', status_code=400)
        
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Arial", size=10)
        
        # Add title
        pdf.set_font("Arial", 'B', 16)
        pdf.cell(200, 10, txt="Loan Amortization Schedule", ln=True, align='C')
        pdf.ln(10)
        
        # Add summary
        pdf.set_font("Arial", size=10)
        pdf.cell(200, 10, txt=f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}", ln=True)
        pdf.ln(5)
        
        # Add headers
        headers = ["Month", "Payment", "Principal", "Interest", "Balance"]
        col_widths = [15, 30, 30, 30, 30]
        
        pdf.set_fill_color(200, 220, 255)
        for i, header in enumerate(headers):
            pdf.cell(col_widths[i], 10, header, border=1, fill=True)
        pdf.ln()
        
        # Add data
        fill = False
        for row in schedule:
            pdf.set_fill_color(230, 240, 255) if fill else pdf.set_fill_color(255, 255, 255)
            pdf.cell(col_widths[0], 10, str(row.get('month', '')), border=1, fill=fill)
            pdf.cell(col_widths[1], 10, f"${row.get('payment', 0):,.2f}", border=1, fill=fill)
            pdf.cell(col_widths[2], 10, f"${row.get('principal', 0):,.2f}", border=1, fill=fill)
            pdf.cell(col_widths[3], 10, f"${row.get('interest', 0):,.2f}", border=1, fill=fill)
            pdf.cell(col_widths[4], 10, f"${row.get('balance', 0):,.2f}", border=1, fill=fill, ln=True)
            fill = not fill
        
        response = make_response(pdf.output(dest='S').encode('latin-1'))
        response.headers.set('Content-Disposition', 'attachment', filename=f'amortization_schedule_{datetime.now().strftime("%Y%m%d_%H%M%S")}.pdf')
        response.headers.set('Content-Type', 'application/pdf')
        return response
        
    except Exception as e:
        logger.exception("Error generating PDF")
        raise InvalidUsage('Failed to generate PDF', status_code=500)

@app.route('/api/export/excel', methods=['POST'])
def export_excel():
    try:
        data = request.get_json() or {}
        schedule = data.get('schedule', [])
        
        if not schedule:
            raise InvalidUsage('No schedule data provided', status_code=400)
        
        wb = Workbook()
        ws = wb.active
        ws.title = "Amortization Schedule"
        
        # Add headers with styling
        headers = ["Month", "Payment", "Principal", "Interest", "Balance"]
        ws.append(headers)
        
        # Add data
        for row in schedule:
            ws.append([
                row.get('month', ''),
                float(row.get('payment', 0)),
                float(row.get('principal', 0)),
                float(row.get('interest', 0)),
                float(row.get('balance', 0))
            ])
        
        # Add number formatting
        from openpyxl.styles import numbers
        for row in ws.iter_rows(min_row=2, max_col=5, max_row=len(schedule)+1):
            for cell in row[1:]:  # Skip the first column (Month)
                cell.number_format = numbers.FORMAT_CURRENCY_USD_SIMPLE
        
        # Auto-adjust column widths
        from openpyxl.utils import get_column_letter
        for i, column in enumerate(ws.columns, 1):
            max_length = 0
            column_letter = get_column_letter(i)
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = (max_length + 2) * 1.2
            ws.column_dimensions[column_letter].width = min(adjusted_width, 30)
        
        # Save to a bytes buffer
        buffer = io.BytesIO()
        wb.save(buffer)
        buffer.seek(0)
        
        response = make_response(buffer.read())
        response.headers.set('Content-Disposition', 
                           f'attachment; filename=amortization_schedule_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx')
        response.headers.set('Content-Type', 
                           'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        return response
        
    except Exception as e:
        logger.exception("Error generating Excel")
        raise InvalidUsage('Failed to generate Excel file', status_code=500)

@app.route('/api/history', methods=['GET'])
def get_history():
    try:
        page = request.args.get('page', 1, type=int)
        per_page = min(request.args.get('per_page', 10, type=int), 100)
        
        pagination = LoanCalculation.query.order_by(
            LoanCalculation.created_at.desc()
        ).paginate(page=page, per_page=per_page, error_out=False)
        
        return jsonify({
            'success': True,
            'calculations': [calc.to_dict() for calc in pagination.items],
            'total': pagination.total,
            'pages': pagination.pages,
            'current_page': page
        })
    except Exception as e:
        logger.exception("Error fetching history")
        raise InvalidUsage('Failed to fetch calculation history', status_code=500)

# Health check endpoint
@app.route('/health')
def health_check():
    try:
        # Test database connection
        db.session.execute('SELECT 1')
        return jsonify({
            'status': 'healthy',
            'database': 'connected',
            'timestamp': datetime.utcnow().isoformat()
        }), 200
    except Exception as e:
        logger.error(f"Health check failed: {str(e)}")
        return jsonify({
            'status': 'unhealthy',
            'database': 'disconnected',
            'error': str(e),
            'timestamp': datetime.utcnow().isoformat()
        }), 500

# Database initialization
def init_db():
    with app.app_context():
        try:
            # Drop all tables and recreate (for development)
            db.drop_all()
            db.create_all()
            logger.info("Database tables created successfully!")
        except Exception as e:
            logger.error(f"Error creating database tables: {e}")
            raise

# Application factory
def create_app():
    # Create necessary directories if they don't exist
    os.makedirs('static/css', exist_ok=True)
    os.makedirs('static/js', exist_ok=True)
    os.makedirs('templates', exist_ok=True)
    
    # Initialize database
    init_db()
    
    return app

if __name__ == '__main__':
    # Install required packages if not already installed
    try:
        import fpdf
        import openpyxl
        import pymysql
    except ImportError:
        import subprocess
        import sys
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', 
                             'fpdf2', 'openpyxl', 'pymysql', 'cryptography'])
    
    # Create and run the application
    app = create_app()
    
    # Print database configuration
    if Config.USE_MYSQL:
        logger.info("=" * 50)
        logger.info("Using MySQL Database")
        logger.info(f"Host: {Config.MYSQL_HOST}:{Config.MYSQL_PORT}")
        logger.info(f"Database: {Config.MYSQL_DB}")
        logger.info(f"User: {Config.MYSQL_USER}")
        logger.info("=" * 50)
    else:
        logger.info("=" * 50)
        logger.info("Using SQLite Database")
        logger.info("=" * 50)
    
    app.run(debug=True, host='0.0.0.0', port=5000)