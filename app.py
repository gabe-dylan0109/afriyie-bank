from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import os
import random
from datetime import datetime
from sqlalchemy import func

# Get the absolute path for the directory where this file is
basedir = os.path.abspath(os.path.dirname(__file__))

app = Flask(__name__)

# --- DATABASE CONFIGURATION ---
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'vbank.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
# --- SECRET KEY (Intentionally weak for Security+ Lab) ---
app.config['SECRET_KEY'] = 'a-very-random-and-long-secret-key-you-must-change'
# ---------------------------------
db = SQLAlchemy(app)


# ============================================================
#  DATABASE MODELS
# ============================================================

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    full_name = db.Column(db.String(120), nullable=True)
    email = db.Column(db.String(120), unique=True, nullable=True)
    phone_number = db.Column(db.String(20), nullable=True)
    role = db.Column(db.String(20), nullable=False, default='customer')  # RBAC
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationship
    accounts = db.relationship('Account', backref='owner', lazy=True)

    def set_password(self, password):
        # Uses PBKDF2:SHA256 by default
        self.password_hash = generate_password_hash(password, method='pbkdf2:sha256')

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Account(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    account_number = db.Column(db.String(10), unique=True, nullable=False)
    account_name = db.Column(db.String(50), nullable=False, default='Main Wallet')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationship
    transactions = db.relationship('Transaction', backref='account', lazy=True,
                                   order_by='Transaction.timestamp.desc()')


class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    account_id = db.Column(db.Integer, db.ForeignKey('account.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    description = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(50), nullable=False, default='General')
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)


# ============================================================
#  HELPER FUNCTIONS
# ============================================================

def generate_account_number():
    """Generate a unique 10-digit account number."""
    while True:
        number = ''.join([str(random.randint(0, 9)) for _ in range(10)])
        if not Account.query.filter_by(account_number=number).first():
            return number


def get_account_balance(account):
    """Calculate balance by summing all transactions for an account."""
    result = db.session.query(func.sum(Transaction.amount)).filter(
        Transaction.account_id == account.id
    ).scalar()
    return result or 0.0


# ============================================================
#  ROUTES — PUBLIC
# ============================================================

@app.route('/')
def login_page():
    return render_template('login.html')


@app.route('/login', methods=['POST'])
def handle_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        user = User.query.filter_by(username=username).first()

        if user and user.check_password(password):
            session['user_id'] = user.id
            session['username'] = user.username
            flash('Logged in successfully!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password.', 'error')
            return render_template('login.html', error="Invalid username or password.")


@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        full_name = request.form['full_name']
        email = request.form['email']
        phone_number = request.form['phone_number']

        # --- Validation ---
        if password != confirm_password:
            flash('Passwords do not match!', 'error')
            return redirect(url_for('signup'))

        if User.query.filter_by(username=username).first():
            flash('Username is already taken.', 'error')
            return redirect(url_for('signup'))

        if User.query.filter_by(email=email).first():
            flash('Email address is already in use.', 'error')
            return redirect(url_for('signup'))

        # --- Create User, Account, and Opening Transaction in one session ---
        try:
            new_user = User(
                username=username,
                full_name=full_name,
                email=email,
                phone_number=phone_number
            )
            new_user.set_password(password)
            db.session.add(new_user)
            db.session.flush()  # Get the user ID before commit

            # Create Main Wallet account
            new_account = Account(
                user_id=new_user.id,
                account_number=generate_account_number(),
                account_name='Main Wallet'
            )
            db.session.add(new_account)
            db.session.flush()  # Get account ID

            # Create opening balance transaction
            opening_transaction = Transaction(
                account_id=new_account.id,
                amount=1000.00,
                description='Opening Balance — Welcome to Afriyie Bank!',
                category='Opening Balance'
            )
            db.session.add(opening_transaction)
            db.session.commit()

            flash('Account created successfully! Please log in.', 'success')
            return redirect(url_for('login_page'))
        except Exception as e:
            db.session.rollback()
            flash(f'An error occurred: {e}', 'error')
            return redirect(url_for('signup'))

    return render_template('signup.html')


@app.route('/logout')
def logout():
    session.pop('user_id', None)
    session.pop('username', None)
    flash('You have been logged out.', 'success')
    return redirect(url_for('login_page'))


# ============================================================
#  ROUTES — PROTECTED (Require Login)
# ============================================================

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        flash('Please log in to access this page.', 'error')
        return redirect(url_for('login_page'))

    user = db.session.get(User, session['user_id'])
    account = Account.query.filter_by(user_id=user.id).first()

    # Calculate real balances from transactions
    total_balance = get_account_balance(account)

    income = db.session.query(func.sum(Transaction.amount)).filter(
        Transaction.account_id == account.id,
        Transaction.amount > 0
    ).scalar() or 0.0

    expenses = db.session.query(func.sum(Transaction.amount)).filter(
        Transaction.account_id == account.id,
        Transaction.amount < 0
    ).scalar() or 0.0

    # Get the 5 most recent transactions
    recent_transactions = Transaction.query.filter_by(
        account_id=account.id
    ).order_by(Transaction.timestamp.desc()).limit(5).all()

    return render_template('dashboard.html',
                           username=user.username,
                           account=account,
                           total_balance=f"{total_balance:,.2f}",
                           income=f"{income:,.2f}",
                           expenses=f"{abs(expenses):,.2f}",
                           transactions=recent_transactions)


@app.route('/transactions')
def transactions():
    if 'user_id' not in session:
        flash('Please log in to access this page.', 'error')
        return redirect(url_for('login_page'))

    user = db.session.get(User, session['user_id'])
    account = Account.query.filter_by(user_id=user.id).first()
    search_query = request.args.get('search_query', '')  # For XSS Lab

    # Build query
    query = Transaction.query.filter_by(account_id=account.id)

    if search_query:
        query = query.filter(Transaction.description.ilike(f'%{search_query}%'))

    all_transactions = query.order_by(Transaction.timestamp.desc()).all()

    return render_template('transactions.html',
                           username=user.username,
                           transactions=all_transactions,
                           search_query=search_query)


@app.route('/transfer', methods=['GET', 'POST'])
def transfer():
    if 'user_id' not in session:
        flash('Please log in to access this page.', 'error')
        return redirect(url_for('login_page'))

    user = db.session.get(User, session['user_id'])
    account = Account.query.filter_by(user_id=user.id).first()
    balance = get_account_balance(account)

    if request.method == 'POST':
        account_number = request.form['account_number']
        note = request.form.get('note', '')

        try:
            amount = float(request.form['amount'])
        except ValueError:
            flash('Invalid amount entered.', 'error')
            return redirect(url_for('transfer'))

        if amount <= 0:
            flash('Amount must be greater than zero.', 'error')
            return redirect(url_for('transfer'))

        if balance < amount:
            flash(f'Insufficient funds! Your balance is GHS {balance:,.2f}.', 'error')
            return redirect(url_for('transfer'))

        # Create the transfer transaction
        description = f'Transfer to Account {account_number}'
        if note:
            description += f' — {note}'

        new_transaction = Transaction(
            account_id=account.id,
            amount=-amount,
            description=description,
            category='Transfer'
        )
        db.session.add(new_transaction)
        db.session.commit()

        flash(f'GHS {amount:,.2f} transferred successfully to {account_number}!', 'success')
        return redirect(url_for('transfer'))

    return render_template('transfer.html',
                           username=user.username,
                           balance=f"{balance:,.2f}")


@app.route('/pay-bills', methods=['GET', 'POST'])
def pay_bills():
    if 'user_id' not in session:
        flash('Please log in to access this page.', 'error')
        return redirect(url_for('login_page'))

    user = db.session.get(User, session['user_id'])
    account = Account.query.filter_by(user_id=user.id).first()
    balance = get_account_balance(account)

    if request.method == 'POST':
        biller = request.form['biller']
        biller_account = request.form['account_number']

        try:
            amount = float(request.form['amount'])
        except ValueError:
            flash('Invalid amount entered.', 'error')
            return redirect(url_for('pay_bills'))

        if amount <= 0:
            flash('Amount must be greater than zero.', 'error')
            return redirect(url_for('pay_bills'))

        if balance < amount:
            flash(f'Insufficient funds! Your balance is GHS {balance:,.2f}.', 'error')
            return redirect(url_for('pay_bills'))

        # Map biller to category
        category_map = {
            'Electricity Company': 'Utilities',
            'Water Company': 'Utilities',
            'Internet Provider': 'Internet',
            'Mobile Credit': 'Mobile Credit'
        }
        category = category_map.get(biller, 'Utilities')

        new_transaction = Transaction(
            account_id=account.id,
            amount=-amount,
            description=f'Bill Payment — {biller} (Acc: {biller_account})',
            category=category
        )
        db.session.add(new_transaction)
        db.session.commit()

        flash(f'GHS {amount:,.2f} paid to {biller} successfully!', 'success')
        return redirect(url_for('pay_bills'))

    return render_template('pay-bills.html',
                           username=user.username,
                           balance=f"{balance:,.2f}")


@app.route('/settings', methods=['GET', 'POST'])
def settings():
    if 'user_id' not in session:
        flash('Please log in to access this page.', 'error')
        return redirect(url_for('login_page'))

    user = db.session.get(User, session['user_id'])
    account = Account.query.filter_by(user_id=user.id).first()

    if request.method == 'POST':
        old_password = request.form['old_password']
        new_password = request.form['new_password']
        confirm_password = request.form['confirm_password']

        if not user.check_password(old_password):
            flash('Invalid old password.', 'error')
            return redirect(url_for('settings'))

        if new_password != confirm_password:
            flash('New passwords do not match.', 'error')
            return redirect(url_for('settings'))

        user.set_password(new_password)
        db.session.commit()

        flash('Password updated successfully!', 'success')
        return redirect(url_for('settings'))

    return render_template('settings.html', user=user, account=account)


@app.route('/support', methods=['GET', 'POST'])
def support():
    if 'user_id' not in session:
        flash('Please log in to access this page.', 'error')
        return redirect(url_for('login_page'))

    user = db.session.get(User, session['user_id'])

    if request.method == 'POST':
        subject = request.form['subject']
        message = request.form['message']
        print(f"[+] Support Ticket from {user.username}! Subject: {subject}")
        flash('Support ticket submitted successfully!', 'success')
        return redirect(url_for('support'))

    return render_template('support.html', user=user)


# ============================================================
#  RUN — Intentional: debug=True, HTTP only, no CSRF
# ============================================================
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8000, debug=True)
