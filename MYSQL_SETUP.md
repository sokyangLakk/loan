# MySQL Setup Guide

This guide will help you configure the Loan Calculator app to use MySQL instead of SQLite.

## Prerequisites

1. **Install MySQL Server**
   - Download and install MySQL from [https://dev.mysql.com/downloads/](https://dev.mysql.com/downloads/)
   - Or install using package manager:
     - Windows: Download MySQL Installer
     - Mac: `brew install mysql`
     - Linux: `sudo apt-get install mysql-server`

2. **Install Python Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

## Configuration Steps

### 1. Create MySQL Database

Open MySQL command line or MySQL Workbench and run:

```sql
CREATE DATABASE loan_calculator CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

Optional: Create a dedicated user for the application:

```sql
CREATE USER 'loan_app'@'localhost' IDENTIFIED BY 'your_secure_password';
GRANT ALL PRIVILEGES ON loan_calculator.* TO 'loan_app'@'localhost';
FLUSH PRIVILEGES;
```

### 2. Configure Environment Variables

Create a `.env` file in the project root directory:

```bash
cp .env.example .env
```

Edit `.env` and set the following variables:

```env
# Enable MySQL
USE_MYSQL=true

# MySQL Configuration
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=your_mysql_password
MYSQL_DB=loan_calculator

# Application Secret Key (change this!)
SECRET_KEY=your-random-secret-key-here
```

**Important:** 
- Replace `your_mysql_password` with your actual MySQL password
- Generate a secure random secret key for production

### 3. Run the Application

The application will automatically create all necessary tables on first run:

```bash
python app.py
```

The app will:
- Connect to MySQL
- Create the `users` and `loan_calculations` tables
- Start the Flask server on http://localhost:5000

## Switching Between SQLite and MySQL

### Use SQLite (Default)
Set in `.env`:
```env
USE_MYSQL=false
```
Or simply don't set it (defaults to SQLite)

### Use MySQL
Set in `.env`:
```env
USE_MYSQL=true
```

## Troubleshooting

### Error: "Can't connect to MySQL server"
- Make sure MySQL service is running
- Check host and port settings
- Verify firewall settings

### Error: "Access denied for user"
- Double-check username and password in `.env`
- Ensure the user has proper permissions on the database

### Error: "Unknown database"
- Make sure you created the database (see Step 1)
- Check database name matches in `.env`

### Connection Pool Issues
The app uses connection pooling with these settings:
- `pool_size`: 10 connections
- `max_overflow`: 20 additional connections
- `pool_recycle`: 280 seconds (reconnect after this time)
- `pool_pre_ping`: True (verify connections before use)

## Database Schema

The application creates two tables:

### users
- `id` (INT, Primary Key)
- `username` (VARCHAR(80), Unique)
- `email` (VARCHAR(120), Unique)
- `password_hash` (VARCHAR(256))
- `created_at` (DATETIME)

### loan_calculations
- `id` (INT, Primary Key)
- `user_id` (INT, Foreign Key -> users.id)
- `loan_amount` (DECIMAL(15,2))
- `interest_rate` (DECIMAL(5,2))
- `term_months` (INT)
- `monthly_payment` (DECIMAL(15,2))
- `total_interest` (DECIMAL(15,2))
- `total_payment` (DECIMAL(15,2))
- `created_at` (DATETIME)

## Production Deployment

For production:

1. **Use environment variables** (don't commit `.env` to git)
2. **Set a strong SECRET_KEY**
3. **Use SSL/TLS** for MySQL connections
4. **Restrict database user permissions** (don't use root)
5. **Enable MySQL slow query log** for performance monitoring
6. **Set up regular backups**

Example production connection string with SSL:
```python
SQLALCHEMY_DATABASE_URI = 'mysql+pymysql://user:pass@host:3306/db?ssl_ca=/path/to/ca.pem'
```

## Backup and Restore

### Backup
```bash
mysqldump -u root -p loan_calculator > backup.sql
```

### Restore
```bash
mysql -u root -p loan_calculator < backup.sql
```

## Performance Tips

1. Add indexes for frequently queried columns
2. Monitor slow queries
3. Adjust pool settings based on traffic
4. Enable MySQL query cache
5. Use read replicas for high traffic

## Support

If you encounter issues:
1. Check MySQL error logs
2. Check Flask application logs
3. Verify all environment variables are set correctly
4. Ensure MySQL version is 5.7+ or MariaDB 10.2+
