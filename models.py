from datetime import datetime
from db_config import Base, db_session
from sqlalchemy import Column, Integer, Float, String, Text, DateTime

class LoanCalculation(Base):
    __tablename__ = 'loan_calculations'
    
    id = Column(Integer, primary_key=True)
    loan_amount = Column(Float, nullable=False)
    interest_rate = Column(Float, nullable=False)
    loan_term = Column(Integer, nullable=False)
    term_type = Column(String(10), nullable=False)  # 'months' or 'years'
    payment_method = Column(String(20), nullable=False)  # 'annuity' or 'linear'
    monthly_payment = Column(Float, nullable=False)
    total_interest = Column(Float, nullable=False)
    total_payment = Column(Float, nullable=False)
    amortization_schedule = Column(Text)  # Store as JSON string
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        """Convert to dictionary for JSON response"""
        import json
        return {
            'id': self.id,
            'loan_amount': self.loan_amount,
            'interest_rate': self.interest_rate,
            'loan_term': self.loan_term,
            'term_type': self.term_type,
            'payment_method': self.payment_method,
            'monthly_payment': self.monthly_payment,
            'total_interest': self.total_interest,
            'total_payment': self.total_payment,
            'amortization_schedule': json.loads(self.amortization_schedule) if self.amortization_schedule else [],
            'created_at': self.created_at.isoformat()
        }
    