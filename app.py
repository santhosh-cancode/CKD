from flask import Flask, render_template, request, redirect, url_for, session
from flask_sqlalchemy import SQLAlchemy
import numpy as np
import pickle

app = Flask(__name__)
app.secret_key = 'your_secret_key'  # Replace with a secure key

# ----------------- Database Config -----------------
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///patients.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# ----------------- Load CKD Prediction Model -----------------
model = pickle.load(open('Kidney.pkl', 'rb'))  # Make sure the model is in the same directory

# ----------------- Database Models -----------------
class Patient(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True)
    password = db.Column(db.String(80))

class PredictionResult(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_username = db.Column(db.String(80))
    prediction = db.Column(db.String(80))

# ----------------- Initialize DB -----------------
with app.app_context():
    db.create_all()

# ----------------- Routes -----------------

# Home Page
@app.route('/')
def home():
    return render_template('index.html')

# Doctor Signup
@app.route('/doctor/signup', methods=['GET', 'POST'])
def doctor_signup():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')

        #  Enforce the doctor username prefix rule
        if not username.startswith("doc_"):
            return "Doctor username must start with 'doc_'. Example: doc_raj"

        if Patient.query.filter_by(username=username).first():
            return 'Doctor already exists!'

        new_doctor = Patient(username=username, password=password)
        db.session.add(new_doctor)
        db.session.commit()
        return redirect(url_for('doctor_login'))
    return render_template('doctor_signup.html')


# Doctor Login
@app.route('/doctor/login', methods=['GET', 'POST'])
def doctor_login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        doctor = Patient.query.filter_by(username=username, password=password).first()
        if doctor:
            session['doctor'] = username
            return redirect(url_for('doctor_dashboard'))
        return 'Invalid credentials'
    return render_template('doctor_login.html')

@app.route('/doctor/dashboard')
def doctor_dashboard():
    if 'doctor' in session:
        # Fetch only patients (excluding doctors)
        all_users = Patient.query.all()
        patients = [user for user in all_users if not user.username.startswith("doc_")]

        patient_results = {}
        for patient in patients:
            result = PredictionResult.query.filter_by(patient_username=patient.username).first()
            if result:
                if result.prediction == '1':
                    patient_results[patient.username] = "Chronic Kidney Disease (CKD)"
                else:
                    patient_results[patient.username] = "No Chronic Kidney Disease"
            else:
                patient_results[patient.username] = 'No prediction available'

        return render_template('doctor_dashboard.html', patient_results=patient_results)
    return redirect(url_for('doctor_login'))


# Doctor Logout
@app.route('/doctor/logout')
def doctor_logout():
    session.pop('doctor', None)
    return redirect(url_for('home'))


# Patient Signup
@app.route('/patient/signup', methods=['GET', 'POST'])
def patient_signup():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        if Patient.query.filter_by(username=username).first():
            return 'Patient already exists!'
        new_patient = Patient(username=username, password=password)
        db.session.add(new_patient)
        db.session.commit()
        return redirect(url_for('patient_login'))
    return render_template('patient_signup.html')

# Patient Login
@app.route('/patient/login', methods=['GET', 'POST'])
def patient_login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = Patient.query.filter_by(username=username, password=password).first()
        if user:
            session['patient'] = username
            return redirect(url_for('predict_form'))
        return 'Invalid credentials'
    return render_template('patient_login.html')

# Patient Logout
@app.route('/patient/logout')
def patient_logout():
    session.pop('patient', None)
    return redirect(url_for('home'))

# Prediction Form
@app.route('/patient/predict', methods=['GET', 'POST'])
def predict_form():
    if 'patient' in session:
        if request.method == 'POST':
            # Collect form values
            sg = float(request.form.get('sg'))
            htn = float(request.form.get('htn'))
            hemo = float(request.form.get('hemo'))
            dm = float(request.form.get('dm'))
            al = float(request.form.get('al'))
            appet = float(request.form.get('appet'))
            rc = float(request.form.get('rc'))
            pc = float(request.form.get('pc'))

            # Predict using the model
            data = np.array([[sg, htn, hemo, dm, al, appet, rc, pc]])
            prediction = int(model.predict(data)[0])  # Ensure int, not string

            # Save prediction in database
            result = PredictionResult(patient_username=session['patient'], prediction=str(prediction))
            db.session.add(result)
            db.session.commit()

            # Save prediction in session and redirect to result page
            session['prediction'] = prediction
            return redirect(url_for('result'))
        
        return render_template('predict.html')
    
    return redirect(url_for('patient_login'))

# Result Page
@app.route('/result')
def result():
    prediction = session.get('prediction', None)
    patient_username = session.get('patient', None)
    
    if prediction is None or patient_username is None:
        return redirect(url_for('home'))
    
    # Display prediction result
    if prediction == 1:
        result_message = f"Oops! 🙁 {patient_username}, you have Chronic Kidney Disease. Please consult a doctor."
        
    else:
        result_message = f"🎉 Congratulations {patient_username}! You don't have Chronic Kidney Disease. Keep rocking."

    return render_template('result.html', prediction=result_message)

# ----------------- Admin Routes -----------------

# Admin Login (default credentials admin/admin)
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        # Check if the username and password match the default admin credentials
        if username == 'admin' and password == 'admin':
            session['admin'] = 'admin'  # Set the session for the admin
            return redirect(url_for('admin_dashboard'))
        return 'Invalid credentials'
    return render_template('admin_login.html')

# Admin Dashboard
@app.route('/admin/dashboard')
def admin_dashboard():
    if 'admin' in session:
        # Fetch all users
        all_users = Patient.query.all()

        # Separate doctors and patients based on username prefix
        doctors = [user.username for user in all_users if user.username.startswith("doc_")]
        patients = [user.username for user in all_users if not user.username.startswith("doc_")]

        # Collect prediction results for patients only
        patient_results = {}
        for patient in patients:
            result = PredictionResult.query.filter_by(patient_username=patient).first()
            if result:
                # Convert the prediction value (1 or 0) into a readable result
                if result.prediction == '1':
                    patient_results[patient] = "Chronic Kidney Disease (CKD)"
                else:
                    patient_results[patient] = "No Chronic Kidney Disease"
            else:
                patient_results[patient] = 'No prediction available'

        # Pass both lists to the admin dashboard
        return render_template('admin_dashboard.html', 
                               patient_results=patient_results,
                               doctors=doctors,
                               patients=patients)
    return redirect(url_for('admin_login'))

# Admin Delete User
@app.route('/admin/delete_user/<username>', methods=['POST'])
def delete_user(username):
    if 'admin' in session:
        user = Patient.query.filter_by(username=username).first()
        if user:
            # Delete related prediction result if any
            PredictionResult.query.filter_by(patient_username=username).delete()
            db.session.delete(user)
            db.session.commit()
        return redirect(url_for('admin_dashboard'))
    return redirect(url_for('admin_login'))


# Admin Logout
@app.route('/admin/logout')
def admin_logout():
    session.pop('admin', None)
    return redirect(url_for('home'))

if __name__ == '__main__':
    app.run(debug=True)
