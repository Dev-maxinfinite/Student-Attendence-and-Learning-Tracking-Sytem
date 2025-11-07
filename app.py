from flask import Flask, render_template, request, jsonify, send_file, session, redirect, url_for
import pandas as pd
from datetime import datetime
import os
import io
import csv
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'

# ==================== CSV FILE INITIALIZATION ====================
def initialize_files():
    # Student Progress CSV
    if not os.path.exists('student_progress.csv'):
        with open('student_progress.csv', 'w') as f:
            f.write('StudentID,Name,Class,Subject,Marks,Grade,Date\n')
    
    # Student CSV
    if not os.path.exists('student.csv'):
        with open('student.csv', 'w') as f:
            f.write('StudentID,Name,Class,Section,RollNumber,ParentName,Contact,Address\n')
    
    # Attendance CSV
    if not os.path.exists('attendance.csv'):
        with open('attendance.csv', 'w') as f:
            f.write('StudentID,Name,Class,Date,Status,Subject\n')
    
    # Game Performance CSV
    if not os.path.exists('game_performance.csv'):
        with open('game_performance.csv', 'w') as f:
            f.write('StudentID,Name,Class,Game,Score,Level,Date\n')

initialize_files()

# ----------------- Improved CSV Helper utilities -----------------
def safe_read_csv(path, **kwargs):
    try:
        # First check if file exists and has content
        if not os.path.exists(path) or os.path.getsize(path) == 0:
            return pd.DataFrame()
        
        # Read with error handling
        return pd.read_csv(path, **kwargs)
    except (FileNotFoundError, pd.errors.EmptyDataError):
        return pd.DataFrame()
    except pd.errors.ParserError as e:
        print(f"Parser error in {path}: {e}")
        # Try to read with different parameters
        try:
            return pd.read_csv(path, error_bad_lines=False, warn_bad_lines=True, **kwargs)
        except:
            return pd.DataFrame()

def fix_csv_issues():
    """Fix any CSV formatting issues"""
    csv_files = ['student_progress.csv', 'student.csv', 'attendance.csv', 'game_performance.csv']
    
    for csv_file in csv_files:
        if os.path.exists(csv_file):
            try:
                # Read the entire file
                with open(csv_file, 'r') as f:
                    lines = f.readlines()
                
                # Write back with proper formatting
                with open(csv_file, 'w') as f:
                    for line in lines:
                        # Clean the line - remove extra commas and whitespace
                        cleaned_line = line.strip()
                        if cleaned_line:
                            f.write(cleaned_line + '\n')
                            
            except Exception as e:
                print(f"Error fixing {csv_file}: {e}")

# Fix CSV issues on startup
fix_csv_issues()

# ==================== AUTHENTICATION ROUTES ====================
@app.route('/')
def home():
    return render_template('home.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '')
        password = request.form.get('password', '')

        if username == 'admin' and password == 'admin123':
            session['user'] = username
            return redirect(url_for('dashboard'))
        else:
            return render_template('login.html', error='Invalid credentials')

    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('home'))

# ==================== MAIN DASHBOARD ====================
@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('dashboard.html')

@app.route('/api/dashboard_stats')
def dashboard_stats():
    """API for dashboard statistics"""
    try:
        progress_df = safe_read_csv('student_progress.csv')
        student_df = safe_read_csv('student.csv')
        attendance_df = safe_read_csv('attendance.csv')
        game_df = safe_read_csv('game_performance.csv')
        
        stats = {
            'total_students': student_df['StudentID'].nunique() if not student_df.empty else 0,
            'total_progress_records': len(progress_df) if not progress_df.empty else 0,
            'total_attendance_records': len(attendance_df) if not attendance_df.empty else 0,
            'total_game_records': len(game_df) if not game_df.empty else 0,
            'average_marks': progress_df['Marks'].mean() if not progress_df.empty and 'Marks' in progress_df.columns else 0
        }
        
        return jsonify(stats)
    except Exception as e:
        return jsonify({'error': str(e)})

# ==================== STUDENT MANAGEMENT ROUTES ====================
@app.route('/student_management')
def student_management():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('student_management.html')

@app.route('/student_details')
def student_details():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('student_details.html')

# ==================== PROGRESS TRACKING ROUTES ====================
@app.route('/progress_dashboard')
def progress_dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('progress_dashboard.html')

@app.route('/add_progress')
def add_progress():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('add_progress.html')

@app.route('/add_student_progress', methods=['POST'])
def add_student_progress():
    try:
        data = request.get_json(silent=True) or {}

        student_id = data.get('student_id', '').strip()
        name = data.get('name', '').strip()
        student_class = data.get('class', '').strip()
        subject = data.get('subject', '').strip()
        marks = data.get('marks', '').strip()

        # Validate fields
        if not all([student_id, name, student_class, subject, marks]):
            return jsonify({"status": "error", "message": "All fields are required"})

        try:
            marks_num = float(marks)
            if marks_num < 0 or marks_num > 100:
                return jsonify({"status": "error", "message": "Marks must be between 0 and 100"})
        except ValueError:
            return jsonify({"status": "error", "message": "Marks must be a valid number"})

        # Grade calculation
        if marks_num >= 90:
            grade = 'A+'
        elif marks_num >= 80:
            grade = 'A'
        elif marks_num >= 70:
            grade = 'B'
        elif marks_num >= 60:
            grade = 'C'
        elif marks_num >= 50:
            grade = 'D'
        else:
            grade = 'F'

        today = datetime.now().strftime('%d-%m-%Y')

        # Safe CSV writing
        try:
            with open('student_progress.csv', 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([student_id, name, student_class, subject, marks_num, grade, today])
        except Exception as e:
            return jsonify({"status": "error", "message": f"Error saving data: {str(e)}"})

        return jsonify({"status": "success", "message": "Progress data added successfully!"})

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)})

@app.route('/get_progress_data')
def get_progress_data():
    try:
        df = safe_read_csv('student_progress.csv')
        if df.empty:
            return jsonify([])
        
        # Ensure all expected columns exist
        expected_columns = ['StudentID', 'Name', 'Class', 'Subject', 'Marks', 'Grade', 'Date']
        for col in expected_columns:
            if col not in df.columns:
                df[col] = ''
        
        return jsonify(df[expected_columns].to_dict(orient='records'))
    except Exception as e:
        print(f"Error in get_progress_data: {e}")
        return jsonify([])

# ==================== GAMES ROUTES ====================
@app.route('/games_dashboard')
def games_dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('games_dashboard.html')

@app.route('/class_games')
def class_games():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('class_games.html')

# Main Subject Games
@app.route('/math_game')
def math_game():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('math_game.html')

@app.route('/english_game')
def english_game():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('english_game.html')

# Class-wise Math Games
@app.route('/class1_math')
def class1_math():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('games/class1_math.html')

@app.route('/class2_math')
def class2_math():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('games/class2_math.html')

@app.route('/class3_math')
def class3_math():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('games/class3_math.html')

@app.route('/class4_math')
def class4_math():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('games/class4_math.html')

@app.route('/class5_math')
def class5_math():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('games/class5_math.html')

# Class-wise English Games
@app.route('/class2_english')
def class2_english():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('games/class2_english.html')

@app.route('/class3_english')
def class3_english():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('games/class3_english.html')

@app.route('/class4_english')
def class4_english():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('games/class4_english.html')

@app.route('/class5_english')
def class5_english():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('games/class5_english.html')

# Class-wise Science Games
@app.route('/class2_science')
def class2_science():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('games/class2_science.html')

@app.route('/class3_science')
def class3_science():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('games/class3_science.html')

@app.route('/class4_science')
def class4_science():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('games/class4_science.html')

@app.route('/class5_science')
def class5_science():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('games/class5_science.html')

# Kindergarten Games
@app.route('/kg_alphabets')
def kg_alphabets():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('games/kg_alphabets.html')

@app.route('/kg_numbers')
def kg_numbers():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('games/kg_numbers.html')

@app.route('/kg_rhymes')
def kg_rhymes():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('games/kg_rhymes.html')

# Nursery Games
@app.route('/nursery_animals')
def nursery_animals():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('games/nursery_animals.html')

@app.route('/nursery_colors')
def nursery_colors():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('games/nursery_colors.html')

@app.route('/nursery_shapes')
def nursery_shapes():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('games/nursery_shapes.html')

# Game Scores and Performance
@app.route('/game_scores')
def game_scores():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('game_scores.html')

@app.route('/save_game_score', methods=['POST'])
def save_game_score():
    try:
        data = request.get_json()
        
        student_id = data.get('student_id', '').strip()
        name = data.get('name', '').strip()
        student_class = data.get('class', '').strip()
        game = data.get('game', '').strip()
        score = data.get('score', '').strip()
        level = data.get('level', 'Beginner').strip()
        
        if not all([student_id, name, student_class, game, score]):
            return jsonify({"status": "error", "message": "All fields are required"})
        
        today = datetime.now().strftime('%d-%m-%Y')
        
        # Save to game performance CSV
        try:
            with open('game_performance.csv', 'a', newline='') as f:
                writer = csv.writer(f)
                writer.writerow([student_id, name, student_class, game, score, level, today])
        except Exception as e:
            return jsonify({"status": "error", "message": f"Error saving score: {str(e)}"})
        
        return jsonify({"status": "success", "message": "Game score saved successfully!"})
    
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)})

@app.route('/get_game_scores')
def get_game_scores():
    try:
        df = safe_read_csv('game_performance.csv')
        if df.empty:
            return jsonify([])
        return jsonify(df.to_dict(orient='records'))
    except Exception as e:
        print(f"Error in get_game_scores: {e}")
        return jsonify([])

# ==================== ATTENDANCE & SCANNER ROUTES ====================
@app.route('/scanner')
def scanner():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('scanner.html')

# ==================== REPORTS ROUTES ====================
@app.route('/reports')
def reports():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('reports.html')

# ==================== PDF GENERATION ====================
@app.route('/download_progress_pdf')
def download_progress_pdf():
    try:
        progress_df = safe_read_csv('student_progress.csv')
        
        if progress_df.empty:
            return jsonify({"status": "error", "message": "No progress data available"})

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=letter)
        elements = []
        styles = getSampleStyleSheet()

        title = Paragraph("Student Progress Report", styles['Title'])
        elements.append(title)
        elements.append(Spacer(1, 12))

        if not progress_df.empty:
            progress_header = ["Student ID", "Name", "Class", "Subject", "Marks", "Grade", "Date"]
            progress_rows = [progress_header]

            for _, row in progress_df.iterrows():
                progress_rows.append([
                    str(row.get('StudentID', '')),
                    str(row.get('Name', '')),
                    str(row.get('Class', '')),
                    str(row.get('Subject', '')),
                    str(row.get('Marks', '')),
                    str(row.get('Grade', '')),
                    str(row.get('Date', ''))
                ])

            progress_table = Table(progress_rows, colWidths=[80, 100, 60, 80, 50, 50, 80])
            progress_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.lightblue),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('FONTSIZE', (0, 1), (-1, -1), 9),
            ]))
            
            elements.append(progress_table)
            
            elements.append(Spacer(1, 20))
            total_students = progress_df['StudentID'].nunique()
            average_marks = progress_df['Marks'].mean() if 'Marks' in progress_df.columns else 0
            elements.append(Paragraph(f"<b>Summary:</b> Total Students: {total_students}, Average Marks: {average_marks:.2f}", styles['Normal']))
            
        else:
            elements.append(Paragraph("No progress data available.", styles['Normal']))

        elements.append(Spacer(1, 20))
        elements.append(Paragraph(f"Generated on: {datetime.now().strftime('%d-%m-%Y %H:%M:%S')}", styles['Italic']))
        
        doc.build(elements)
        buffer.seek(0)

        return send_file(
            buffer,
            as_attachment=True,
            download_name=f"Student_Progress_Report_{datetime.now().strftime('%d%m%Y')}.pdf",
            mimetype='application/pdf'
        )

    except Exception as e:
        return jsonify({"status": "error", "message": f"PDF generation failed: {str(e)}"}), 500

# ==================== CSV CLEANUP ROUTE ====================
@app.route('/fix_csv_data')
def fix_csv_data():
    """Route to manually fix CSV data"""
    if 'user' not in session:
        return redirect(url_for('login'))
    
    fix_csv_issues()
    return jsonify({"status": "success", "message": "CSV files cleaned up successfully!"})

# ==================== MAIN APPLICATION ====================
if __name__ == '__main__':
    print("🚀 Starting Complete Student Management System...")
    print("📊 Server running at: http://localhost:5000")
    print("📚 Available Modules:")
    print("   ✅ Student Management")
    print("   ✅ Progress Tracking") 
    print("   ✅ Educational Games")
    print("   ✅ Attendance Scanner")
    print("   ✅ Reports & Analytics")
    print("🎮 Games Module Features:")
    print("   📐 Math Games: Class 1-5")
    print("   📚 English Games: Class 2-5") 
    print("   🔬 Science Games: Class 2-5")
    print("   👶 Kindergarten: Alphabets, Numbers, Rhymes")
    print("   🧸 Nursery: Animals, Colors, Shapes")
    print("🔧 CSV Error Handling: Enabled")
    app.run(debug=True, host='0.0.0.0', port=5000)