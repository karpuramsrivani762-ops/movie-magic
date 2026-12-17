# Movie Magic – Smart Movie Ticket Booking System

A modern, beginner-friendly Smart Movie Ticket Booking web application built with **Python Flask**, **HTML/CSS/JavaScript** (embedded inside `templates/` with no `static/` folder), and **AWS Boto3** (**Amazon DynamoDB**, **Amazon SNS**, **AWS IAM**, and **Amazon EC2**).

## Quickstart
1. Create a virtual environment and install dependencies:
   ```powershell
   python -m venv .venv
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
   *(Or run directly without activating: `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`)*
2. Run the Flask server:
   ```powershell
   python app.py
   # Or: .\.venv\Scripts\python.exe app.py
   ```
3. Open `http://127.0.0.1:5000` in your browser.

See [DOCUMENTATION.md](DOCUMENTATION.md) for the complete architecture, DynamoDB table schemas, manual AWS Console creation steps, IAM policy JSON, SNS setup, and EC2 deployment guide.
