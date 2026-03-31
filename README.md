# Afriyie Bank: Vulnerable Web Application Architecture

## 📌 Project Overview
Afriyie Bank is a custom-built, purposely vulnerable web application designed to simulate a realistic fintech environment for penetration testing and security research. The application was developed to demonstrate the exploitation of common web vulnerabilities (OWASP Top 10) and to practice secure code review methodologies.

**Skills Demonstrated:**
- Full-Stack Web Development (Python/Flask, SQLite) 
- Frontend Vulnerability Exploitation (Reflected XSS)
- Backend Misconfiguration Analysis
- Secure Code Auditing

---

## 🏗️ Technical Architecture
- **Backend:** Python, Flask Framework
- **Database:** SQLite (Custom relational schema for users and transactions)
- **Frontend:** HTML5, Jinja2 Templating, Tailwind CSS
- **Authentication:** Session-based with encrypted password hashing (Werkzeug Security)

---

## 🎯 Engineered Vulnerabilities & Exploitation

### 1. Reflected Cross-Site Scripting (XSS)
The application intentionally lacks input sanitization and output encoding on the `/transactions` search route. By disabling the Jinja2 auto-escaping (`| safe` filter), the application becomes highly susceptible to arbitrary JavaScript execution.

**Proof of Concept:**
An attacker can inject a malicious payload into the transaction search bar, which is then reflected directly into the victim's DOM. 

`[INSERT YOUR NEW XSS ALERT SCREENSHOT HERE]`

### 2. Backend Misconfigurations & Weak Secrets
During the code review phase, several critical infrastructure flaws were engineered into the application backend (`app.py`):
- **Debug Mode Enabled:** The Werkzeug debugger is left active (`debug=True`), potentially allowing an attacker to access an interactive Python console and achieve Remote Code Execution (RCE) if an unhandled exception is triggered.
- **Hardcoded Cryptographic Secrets:** The application utilizes a weak, hardcoded `SECRET_KEY`, making it vulnerable to cryptographic brute-forcing and session hijacking attacks.

---

## 🛠️ Installation & Local Deployment
To run this application locally for security research:

```bash
# Clone the repository
git clone [https://github.com/yourusername/afriyie-bank.git](https://github.com/yourusername/afriyie-bank.git)

# Navigate to the directory
cd afriyie-bank

# Install dependencies (Flask)
pip install -r requirements.txt

# Initialize the database and run the server
python3 create_db.py
python3 app.py
