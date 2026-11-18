
# Examination Management Portal

A web-based Examination Management Portal developed as part of the **IIT Madras BS in Data Science – Application Development I (MAD1)** project.

The application manages examinations, examiner assignments, slot bookings, and student evaluations through role-based access.

## Features

### Admin
- Manage courses, examinations, and evaluation rubrics.
- Approve and manage examiners.
- Assign examiners to examinations.
- Manage examination slots and student bookings.
- Reschedule bookings and reassign examiners.
- View registered students, examiners, and results.

### Examiner
- Register and log in after admin approval.
- Create and manage examination slots.
- View students booked for assigned slots.
- Evaluate students using rubrics.
- Submit marks and remarks.

### Student
- Register and log in.
- Browse and search available examinations.
- Book and cancel examination slots.
- View examination schedules and booking history.
- View published results and feedback.

## Tech Stack

- **Backend:** Python, Flask
- **Frontend:** HTML, CSS, Bootstrap, Jinja2
- **Database:** SQLite

## Installation and Setup

### 1. Create a virtual environment

```bash
python3 -m venv venv
```

### 2. Activate the environment

**macOS/Linux:**
```bash
source venv/bin/activate
```

**Windows:**
```bash
venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Run the application

```bash
python app.py
```

### 5. Open in browser

Visit:

http://127.0.0.1:5001

## Database

The application uses SQLite for data storage. Database tables are created programmatically during initialization.

## Project Details

- **Course:** Application Development I (MAD1)
- **Institution:** IIT Madras
- **Project:** Examination Management Portal
