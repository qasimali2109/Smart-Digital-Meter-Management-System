# Smart Digital Meter Management System

A Flask and MySQL-based Smart Digital Electricity Meter Management System that automates electricity consumption tracking, billing, QR-code bill access, and payment-status management through a software-based meter simulation.

## Project Overview

Traditional electricity meter systems often depend on manual meter readings and billing processes. This project demonstrates how these operations can be automated using Python, Flask, and MySQL.

The system simulates electricity consumption, stores meter readings in a database, generates monthly electricity bills, and provides consumers with QR-code access to their billing information.

## Key Features

- **Automatic Meter Simulation:** Simulates electricity consumption and updates meter readings automatically.
- **MySQL Database Integration:** Stores consumer records, readings, bills, messages, and settings.
- **Automated Billing:** Calculates electricity bills at the end of each simulated billing cycle.
- **QR Code Generation:** Generates QR codes that allow consumers to access their bills.
- **Payment Simulation:** Demonstrates payment processing and payment confirmation.
- **Supply Management:** Simulates electricity disconnection for overdue unpaid bills and restoration after payment.
- **Admin Dashboard:** Allows administrators to manage consumers and monitor the system.
- **Live Meter Display:** Displays simulated meter readings and connection status.

## Technologies Used

| Technology | Purpose |
|---|---|
| Python | Backend programming |
| Flask | Web application framework |
| MySQL | Database management |
| PyMySQL | MySQL connectivity |
| HTML5 | Web page structure |
| CSS3 | User interface styling |
| QR Code | Digital bill access |

## System Architecture

1. The meter simulator generates electricity consumption readings.
2. The application stores readings in the MySQL database.
3. At the end of a billing cycle, the system calculates the electricity bill.
4. A QR code is generated for consumer bill access.
5. The consumer can open the bill through a mobile device.
6. The payment simulation updates the bill status.
7. The system demonstrates supply disconnection and restoration.

## Database Structure

The project uses MySQL to maintain system records.

Main database tables include:

- `consumers` — Consumer information.
- `readings` — Electricity meter readings.
- `bills` — Generated electricity bills.
- `messages` — Payment and system message records.
- `settings` — System configuration.

## Project Structure

```text
Smart-Digital-Meter-Management-System/
│
├── app.py
├── schema.sql
├── requirements.txt
├── README.md
├── .env.example
├── .gitignore
│
├── static/
│   └── style.css
│
└── templates/
    ├── login.html
    ├── admin.html
    ├── bill.html
    └── meter.html
```

## Installation and Setup

### 1. Requirements

Install the following software:

- Python 3.10 or later
- MySQL Server
- MySQL Workbench (recommended)
- Git (optional)

### 2. Clone the Repository

```bash
git clone https://github.com/qasimali2109/Smart-Digital-Meter-Management-System.git
```

Navigate into the project directory:

```bash
cd Smart-Digital-Meter-Management-System
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment Variables

Create a copy of `.env.example` and rename it to `.env`.

Update the database settings according to your local MySQL configuration.

Example:

```env
DB_HOST=localhost
DB_PORT=3306
DB_USER=root
DB_PASS=your_mysql_password
DB_NAME=smart_meter
```

Keep your `.env` file private. Never upload database passwords or secret credentials to GitHub.

### 5. Run the Application

```bash
python app.py
```

### 6. Open the Application

Open your browser and visit:

```text
http://localhost:5000
```

The default demonstration login is:

- Username: `admin`
- Password: `admin123`

Change default credentials before using the application beyond a local demonstration.

## Simulation Configuration

The application supports configurable simulation speed.

| Setting | Default Value | Purpose |
|---|---:|---|
| `SECONDS_PER_DAY` | 24 | Controls simulated time speed |
| `MONTH_DAYS` | 3 | Number of simulated days in a billing cycle |
| `DUE_DAYS` | 1 | Simulated payment due period |
| `PORT` | 5000 | Application server port |

The default demonstration configuration represents one simulated day in approximately 24 real seconds and one billing cycle in approximately 72 seconds.

These are demonstration settings, not real-world electricity billing intervals.

## Important Project Limitations

This project is an academic software simulation.

- Electricity consumption is simulated in software; no physical smart meter hardware is connected.
- Payment processing is simulated; no real JazzCash, Easypaisa, or banking transaction is performed.
- SMS notifications are represented through application message records rather than a live SMS gateway.
- Electricity disconnection and restoration are simulated; no physical electrical supply is controlled.

## Future Improvements

- ESP32-based physical smart meter integration.
- Real-time IoT electricity monitoring.
- GSM-based notifications.
- JazzCash and Easypaisa payment gateway integration.
- Consumer authentication and account management.
- Cloud-based database and deployment.

## Learning Outcomes

This project demonstrates practical implementation of:

- Python backend development.
- Flask web application development.
- MySQL database integration.
- Automated data processing.
- QR-code generation.
- Billing calculations.
- Software simulation and system management.

## Author

**Qasim Hussain**

GitHub: [@qasimali2109](https://github.com/qasimali2109)

## License

This project is available for educational and learning purposes. A formal open-source license has not yet been added.
