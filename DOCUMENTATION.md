# Movie Magic – Smart Movie Ticket Booking System

## 1. Project Overview
**Movie Magic** is a full-stack, cloud-ready **Smart Movie Ticket Booking System** built with **Python Flask**, **HTML/CSS/JavaScript**, and **AWS Boto3** (`Amazon DynamoDB`, `Amazon SNS`, `AWS IAM`, and `Amazon EC2`).

### Key Smart Features
- **Smart Mood Matcher & Personalized Picks:** Recommends films based on user genre preferences (`preferred_genre`) and tonight's mood chips.
- **Smart Seat Recommendation Engine (`/api/showtimes/<show_id>/smart-seats`):** Automatically selects optimal centered contiguous seats (Standard rows `C`/`D` or VIP Recliner rows `E`/`F`) for 1–6 guests.
- **Live Crowd & Occupancy Indicator:** Shows real-time seat availability (`Seats Available`, `Filling Fast`, `Almost Full`).
- **Concurrency-Safe Seat Locking:** Uses DynamoDB conditional updates (`ConditionExpression="size(booked_seats) = :expected_len"`) to prevent double-booking of seats.
- **Instant Digital E-Tickets & Amazon SNS Alerts:** Generates a digital booking pass (`MM-YYMMDD-XXXXXX`) and publishes confirmation/cancellation notifications via **Amazon SNS**.
- **Seamless Local Demo Fallback:** If AWS credentials are not yet configured locally, `app.py` automatically runs in **Local Demo Mode** (`MOVIE_MAGIC_MODE=auto`) so beginners can test the entire UI immediately before deploying to AWS.

---

## 2. Folder Structure
This project follows a clean, beginner-friendly structure with **no separate `static/` folder** (all CSS and JavaScript are embedded directly inside the HTML templates):

```text
mm2/
├── app.py                     # Complete Python Flask + Boto3 backend
├── requirements.txt           # Python dependencies (Flask, Boto3, Gunicorn)
├── README.md                  # Quickstart guide
├── DOCUMENTATION.md           # Full project & AWS setup documentation
└── templates/
    ├── index.html             # Home page, movie catalog, mood matcher & filters
    ├── movie_detail.html      # Showtimes, interactive seat map, Smart Pick & checkout
    ├── bookings.html          # My Digital E-Tickets & booking cancellation
    ├── auth.html              # User login & registration with genre preference
    └── aws_status.html        # Live AWS DynamoDB / SNS health & seeding dashboard
```

---

## 3. System Architecture

```text
+-----------------------+       HTTP/JSON       +-----------------------------+
|  Browser Frontend     | <-------------------> |  Python Flask (app.py)      |
|  HTML + CSS + JS      |                       |  Running on Amazon EC2      |
|  (templates/*.html)   |                       |  with attached IAM Role     |
+-----------------------+                       +--------------+--------------+
                                                               | Boto3 SDK
                                         +---------------------+---------------------+
                                         |                                           |
                                         v                                           v
                          +------------------------------+            +-----------------------------+
                          |      Amazon DynamoDB         |            |         Amazon SNS          |
                          | - MovieMagic_Users           |            |  Booking Confirmation &     |
                          | - MovieMagic_Movies          |            |  Cancellation Email/SMS     |
                          | - MovieMagic_Showtimes       |            +-----------------------------+
                          | - MovieMagic_Bookings        |
                          +------------------------------+
```

---

## 4. Amazon DynamoDB Database Design

Movie Magic uses **4 dedicated DynamoDB tables**, each designed with a simple **String Partition Key** so beginners can create and connect them effortlessly without complex secondary indexes.

| # | Table Name | Partition Key (Type) | Key Attributes | Purpose |
|---|---|---|---|---|
| 1 | `MovieMagic_Users` | `email` (`String`) | `user_id`, `full_name`, `phone`, `password_hash`, `preferred_genre`, `created_at` | Stores registered user profiles, hashed passwords, and preferred genre for Smart Picks. |
| 2 | `MovieMagic_Movies` | `movie_id` (`String`) | `title`, `genre`, `language`, `duration_mins`, `rating`, `imdb_score`, `description`, `cast`, `smart_tags`, `is_trending` | Stores the movie catalog and metadata used for discovery and mood matching. |
| 3 | `MovieMagic_Showtimes` | `show_id` (`String`) | `movie_id`, `theater_name`, `city`, `screen_name`, `show_date`, `show_time`, `format`, `base_price`, `vip_price`, `total_seats`, `booked_seats` | Stores theater schedules, pricing tiers, and the live list of booked seat IDs (`["C4", "D5"]`). |
| 4 | `MovieMagic_Bookings` | `booking_id` (`String`) | `user_email`, `customer_name`, `movie_id`, `movie_title`, `show_id`, `theater_name`, `show_date`, `show_time`, `seats`, `total_amount`, `booking_status`, `sns_notification_status`, `booked_at` | Stores confirmed and cancelled ticket transactions and SNS delivery status. |

### How to Create the Tables Manually in AWS Console
1. Sign in to the **AWS Management Console** and select your desired region (e.g., `us-east-1`).
2. Open the **Amazon DynamoDB** service and click **Create table**.
3. Create each of the 4 tables below using **On-demand** (or Free Tier Provisioned 5 RCU / 5 WCU) capacity:
   - **Table 1:**
     - **Table name:** `MovieMagic_Users`
     - **Partition key:** `email` (select **String**)
     - Leave Sort key empty &rarr; Click **Create table**.
   - **Table 2:**
     - **Table name:** `MovieMagic_Movies`
     - **Partition key:** `movie_id` (select **String**)
     - Leave Sort key empty &rarr; Click **Create table**.
   - **Table 3:**
     - **Table name:** `MovieMagic_Showtimes`
     - **Partition key:** `show_id` (select **String**)
     - Leave Sort key empty &rarr; Click **Create table**.
   - **Table 4:**
     - **Table name:** `MovieMagic_Bookings`
     - **Partition key:** `booking_id` (select **String**)
     - Leave Sort key empty &rarr; Click **Create table**.
4. Wait until all 4 tables show status **Active**.
5. Once `app.py` connects to AWS, it automatically populates `MovieMagic_Movies` and `MovieMagic_Showtimes` with sample movies and showtimes (or click **Seed Sample Movies & Showtimes** on `/aws-status`).

### How `app.py` Connects to DynamoDB via Boto3
Inside `app.py`, `MovieMagicStore._connect()` initializes a Boto3 session and loads each table resource:
```python
session_aws = boto3.session.Session(region_name=AWS_REGION)
self.dynamodb = session_aws.resource("dynamodb")
self.tables["movies"] = self.dynamodb.Table("MovieMagic_Movies")
```
Helper functions `to_dynamodb()` and `to_native()` convert Python `float` values to/from DynamoDB `Decimal` values automatically.

---

## 5. Amazon SNS Integration Guide

Amazon SNS (Simple Notification Service) sends automated confirmation and cancellation alerts whenever tickets are booked or cancelled.

### Manual AWS Console Setup for SNS
1. Open **Amazon SNS** in the AWS Console (same region as DynamoDB, e.g., `us-east-1`).
2. Go to **Topics** &rarr; Click **Create topic**.
3. Choose **Standard**, enter name `MovieMagicNotifications`, and click **Create topic**.
4. Copy the generated **Topic ARN** (e.g., `arn:aws:sns:us-east-1:123456789012:MovieMagicNotifications`).
5. Click **Create subscription**:
   - **Protocol:** `Email` (or `SMS`)
   - **Endpoint:** Your email address (or phone number in E.164 format like `+15551234567`)
6. Open your inbox and click **Confirm subscription** in the AWS email.
7. Set the environment variable before starting `app.py`:
   ```bash
   export SNS_TOPIC_ARN="arn:aws:sns:us-east-1:123456789012:MovieMagicNotifications"
   ```

---

## 6. AWS IAM Configuration (Least Privilege)

Never hardcode AWS access keys inside `app.py`. Use an **IAM Role** when hosting on Amazon EC2, or an IAM user with AWS CLI (`aws configure`) for local testing.

### Recommended IAM Policy JSON
Create a custom IAM policy named `MovieMagicAppPolicy` (replace `<REGION>` and `<ACCOUNT_ID>`):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "MovieMagicDynamoDBAccess",
      "Effect": "Allow",
      "Action": [
        "dynamodb:DescribeTable",
        "dynamodb:GetItem",
        "dynamodb:PutItem",
        "dynamodb:UpdateItem",
        "dynamodb:Scan",
        "dynamodb:Query"
      ],
      "Resource": [
        "arn:aws:dynamodb:<REGION>:<ACCOUNT_ID>:table/MovieMagic_Users",
        "arn:aws:dynamodb:<REGION>:<ACCOUNT_ID>:table/MovieMagic_Movies",
        "arn:aws:dynamodb:<REGION>:<ACCOUNT_ID>:table/MovieMagic_Showtimes",
        "arn:aws:dynamodb:<REGION>:<ACCOUNT_ID>:table/MovieMagic_Bookings"
      ]
    },
    {
      "Sid": "MovieMagicSNSAccess",
      "Effect": "Allow",
      "Action": [
        "sns:Publish"
      ],
      "Resource": "arn:aws:sns:<REGION>:<ACCOUNT_ID>:MovieMagicNotifications"
    }
  ]
}
```

### Attaching IAM Role to EC2
1. Go to **IAM &rarr; Roles &rarr; Create role**.
2. Select **AWS service** &rarr; **EC2** &rarr; Next.
3. Attach `MovieMagicAppPolicy` and name the role `MovieMagicEC2Role`.
4. Attach `MovieMagicEC2Role` to your EC2 instance under **Actions &rarr; Security &rarr; Modify IAM role**.

---

## 7. Amazon EC2 Deployment Guide

### Step 1: Launch an EC2 Instance
1. Open **EC2** in AWS Console &rarr; **Launch instance**.
2. Choose **Amazon Linux 2023** or **Ubuntu 24.04 LTS** (`t2.micro` or `t3.micro` Free Tier).
3. Configure **Security Group** inbound rules:
   - SSH (`22`) from Your IP
   - Custom TCP (`5000`) from `0.0.0.0/0` (or HTTP `80` if using Nginx reverse proxy)
4. Attach the `MovieMagicEC2Role` IAM role.

### Step 2: Install & Run Movie Magic on EC2
```bash
# 1. Update system and install Python + pip
sudo apt update && sudo apt install -y python3 python3-pip python3-venv git

# 2. Upload or clone your project into ~/movie-magic
cd ~/movie-magic
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 3. Configure environment variables
export AWS_REGION="us-east-1"
export MOVIE_MAGIC_MODE="aws"
export FLASK_SECRET_KEY="replace-with-strong-random-secret"
export SNS_TOPIC_ARN="arn:aws:sns:us-east-1:123456789012:MovieMagicNotifications"

# 4. Run production server with Gunicorn
gunicorn -w 3 -b 0.0.0.0:5000 app:app
```

### Step 3: Verify Deployment
- Open `http://<EC2-PUBLIC-IP>:5000` in your browser.
- Visit `http://<EC2-PUBLIC-IP>:5000/health` for JSON health status (useful for AWS ALB Target Group health checks).
- Visit `http://<EC2-PUBLIC-IP>:5000/aws-status` to confirm all 4 DynamoDB tables and SNS are active.

---

## 8. Running Locally (Beginner Quickstart)
```powershell
python -m venv .venv
# Windows PowerShell (allows venv activation in current terminal session):
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
python app.py
```
*(Alternatively, you can run directly without activating: `.\.venv\Scripts\python.exe app.py`.)*
Open `http://127.0.0.1:5000` in your browser. Without AWS credentials, Movie Magic automatically runs in **Local Demo Mode** with preloaded movies and showtimes. When you run `aws configure` and create the 4 DynamoDB tables, restart `app.py` and it will switch to **AWS Live** automatically!
