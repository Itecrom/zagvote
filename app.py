import sqlite3
import os
import re
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, send_from_directory
from functools import wraps

app = Flask(__name__)
app.secret_key = 'zagvote_secret_key_2024'
DB_PATH = 'zagvote.db'

# Database initialization
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    # Voters table
    c.execute('''
        CREATE TABLE IF NOT EXISTS voters (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT UNIQUE NOT NULL
        )
    ''')
    
    # Categories table
    c.execute('''
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            description TEXT
        )
    ''')
    
    # Nominees table
    c.execute('''
        CREATE TABLE IF NOT EXISTS nominees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category_id INTEGER NOT NULL,
            FOREIGN KEY (category_id) REFERENCES categories(id)
        )
    ''')
    
    # Votes table
    c.execute('''
        CREATE TABLE IF NOT EXISTS votes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            voter_phone TEXT NOT NULL,
            category_id INTEGER NOT NULL,
            nominee_id INTEGER NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (category_id) REFERENCES categories(id),
            FOREIGN KEY (nominee_id) REFERENCES nominees(id),
            UNIQUE(voter_phone, category_id)
        )
    ''')
    
    conn.commit()
    conn.close()

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def parse_voters_file():
    """Parse the voters.tx file and populate the database"""
    voters = []
    with open('voters.tx', 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            # Match pattern: Name: phone or Name\tphone
            match = re.match(r'^(.+?):\s*(\d+)$', line)
            if match:
                name = match.group(1).strip()
                phone = match.group(2).strip()
                voters.append((name, phone))
    return voters

def seed_voters():
    """Seed voters from file if not already in DB"""
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT COUNT(*) FROM voters')
    count = c.fetchone()[0]
    
    if count == 0:
        voters = parse_voters_file()
        for name, phone in voters:
            try:
                c.execute('INSERT INTO voters (name, phone) VALUES (?, ?)', (name, phone))
            except sqlite3.IntegrityError:
                pass
        conn.commit()
    conn.close()

def seed_categories_and_nominees():
    """Seed categories and nominees if not already in DB"""
    conn = get_db()
    c = conn.cursor()
    
    c.execute('SELECT COUNT(*) FROM categories')
    if c.fetchone()[0] == 0:
        categories = [
            ('Lead Vocalist', 'Best lead vocal performance'),
            ('Backup Vocalist', 'Best backup vocal support'),
            ('Guitarist', 'Best guitar playing'),
            ('Keyboardist', 'Best keyboard playing'),
            ('Drummer', 'Best drum performance'),
            ('Choir Director', 'Best choir leadership'),
            ('Sound Engineer', 'Best sound management')
        ]
        for name, desc in categories:
            c.execute('INSERT INTO categories (name, description) VALUES (?, ?)', (name, desc))
        conn.commit()
    
    c.execute('SELECT COUNT(*) FROM nominees')
    if c.fetchone()[0] == 0:
        # Get some names from voters to use as nominees
        c.execute('SELECT name FROM voters LIMIT 30')
        voter_names = [row[0] for row in c.fetchall()]
        
        c.execute('SELECT id FROM categories')
        category_ids = [row[0] for row in c.fetchall()]
        
        nominees = [
            ('Pastor Charles Master', 1), ('Elder Joseph Chunga', 1), ('Elder Lihoma', 1),
            ('Elder Gift Makanje', 1), ('Elder Enerst. Gidala', 1), ('Pastor Philemon Kalogwire', 1),
            ('Elder Bertha Chabvula', 2), ('Elder Martin C.E. Kumbani', 2), ('Elder Charles Chiwaula', 2),
            ('Elder Dellings Phiri', 2), ('Elder Thandizo Josiah', 2), ('Elder Nankuyu', 2),
            ('Elder Pindani', 3), ('Elder Wiseman Malema', 3), ('Elder Mphatso Zidana', 3),
            ('Elder Chiccu Sikaponda', 3), ('Elder Praise Gidala', 3), ('Elder Precious Sikaponda', 3),
            ('Rev. Symon Msisya', 4), ('Elder Semu Banda', 4), ('Elder Chuzu', 4),
            ('Elder Leonard Mhone', 4), ('Elder Regina Nankuyu', 4), ('Mai Busa Kalogwire', 4),
            ('Mai Busa Linda Msisya', 5), ('Elder Mrs. Pindani', 5), ('Elder Mrs. Mwathunga', 5),
            ('Elder Chimbulumata', 6), ('Elder Jimmy Masamba', 6), ('JOSEPH MWENYE', 6),
            ('SANDRA KAUNDE', 7), ('TIYAMIKE ENOCK', 7), ('BINAH KHANI', 7),
            ('ANDREW KHOLOWA', 7), ('HENRY NYENYEZI', 7), ('RACHEL KAYIRA', 7)
        ]
        
        for name, cat_id in nominees:
            try:
                c.execute('INSERT INTO nominees (name, category_id) VALUES (?, ?)', (name, cat_id))
            except sqlite3.IntegrityError:
                pass
        conn.commit()
    conn.close()

# Initialize database and seed data
init_db()
seed_voters()
seed_categories_and_nominees()

# Helper functions
def mask_phone(phone):
    """Mask phone number showing first 3 and last 2 digits"""
    if len(phone) <= 5:
        return phone
    return phone[:3] + 'xxxx' + phone[-2:]

def get_voter_by_phone(phone):
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT * FROM voters WHERE phone = ?', (phone,))
    voter = c.fetchone()
    conn.close()
    return voter

def has_voted(phone):
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT COUNT(*) FROM votes WHERE voter_phone = ?', (phone,))
    count = c.fetchone()[0]
    conn.close()
    return count > 0

def get_categories():
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT * FROM categories ORDER BY id')
    categories = c.fetchall()
    conn.close()
    return categories

def get_nominees_by_category(category_id):
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT * FROM nominees WHERE category_id = ? ORDER BY name', (category_id,))
    nominees = c.fetchall()
    conn.close()
    return nominees

def get_vote_counts():
    conn = get_db()
    c = conn.cursor()
    c.execute('''
        SELECT c.name as category, n.name as nominee, COUNT(v.id) as votes
        FROM categories c
        JOIN nominees n ON c.id = n.category_id
        LEFT JOIN votes v ON n.id = v.nominee_id
        GROUP BY n.id
        ORDER BY c.id, votes DESC
    ''')
    results = c.fetchall()
    conn.close()
    return results

def get_analytics_data():
    conn = get_db()
    c = conn.cursor()
    
    # Get vote counts per category per nominee
    c.execute('''
        SELECT c.id, c.name, n.id, n.name, COUNT(v.id) as votes
        FROM categories c
        JOIN nominees n ON c.id = n.category_id
        LEFT JOIN votes v ON n.id = v.nominee_id
        GROUP BY n.id
        ORDER BY c.id, votes DESC
    ''')
    results = c.fetchall()
    
    # Organize by category
    analytics = {}
    for row in results:
        cat_id, cat_name, nom_id, nom_name, votes = row
        if cat_id not in analytics:
            analytics[cat_id] = {
                'name': cat_name,
                'nominees': []
            }
        analytics[cat_id]['nominees'].append({
            'id': nom_id,
            'name': nom_name,
            'votes': votes
        })
    
    conn.close()
    return analytics

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/verify', methods=['POST'])
def verify():
    phone = request.form.get('phone', '').strip()
    
    if not phone or not phone.isdigit():
        flash('Please enter a valid phone number.', 'error')
        return redirect(url_for('index'))
    
    voter = get_voter_by_phone(phone)
    
    if not voter:
        flash('Phone number not found in the system. You are not eligible to vote.', 'error')
        return redirect(url_for('index'))
    
    if has_voted(phone):
        session['voter_phone'] = phone
        session['voter_name'] = voter['name']
        return redirect(url_for('already_voted'))
    
    session['voter_phone'] = phone
    session['voter_name'] = voter['name']
    session['masked_phone'] = mask_phone(phone)
    
    return redirect(url_for('welcome'))

@app.route('/welcome')
def welcome():
    if 'voter_phone' not in session:
        return redirect(url_for('index'))
    return render_template('welcome.html', 
                           masked_phone=session.get('masked_phone'),
                           voter_name=session.get('voter_name'))

@app.route('/vote')
def vote():
    if 'voter_phone' not in session:
        return redirect(url_for('index'))
    
    if has_voted(session['voter_phone']):
        return redirect(url_for('already_voted'))
    
    categories = get_categories()
    categories_with_nominees = []
    for cat in categories:
        nominees = get_nominees_by_category(cat['id'])
        nominees_list = [dict(nom) for nom in nominees]
        categories_with_nominees.append({
            'id': cat['id'],
            'name': cat['name'],
            'description': cat['description'],
            'nominees': nominees_list
        })
    # Convert to plain dicts for JSON serialization in template
    categories_plain = [dict(cat) for cat in categories_with_nominees]
    return render_template('vote.html', categories=categories_with_nominees, categories_plain=categories_plain)

@app.route('/submit_vote', methods=['POST'])
def submit_vote():
    if 'voter_phone' not in session:
        return redirect(url_for('index'))
    
    phone = session['voter_phone']
    
    if has_voted(phone):
        return redirect(url_for('already_voted'))
    
    categories = get_categories()
    conn = get_db()
    c = conn.cursor()
    
    votes_submitted = 0
    for category in categories:
        category_id = category['id']
        nominee_id = request.form.get(f'category_{category_id}')
        
        if nominee_id:
            try:
                c.execute('INSERT INTO votes (voter_phone, category_id, nominee_id) VALUES (?, ?, ?)',
                          (phone, category_id, nominee_id))
                votes_submitted += 1
            except sqlite3.IntegrityError:
                flash(f'You have already voted in {category["name"]}.', 'error')
    
    conn.commit()
    conn.close()
    
    if votes_submitted > 0:
        flash(f'Successfully submitted {votes_submitted} vote(s)!', 'success')
    
    return redirect(url_for('success'))

@app.route('/success')
def success():
    if 'voter_phone' not in session:
        return redirect(url_for('index'))
    return render_template('success.html', voter_name=session.get('voter_name'))

@app.route('/already_voted')
def already_voted():
    if 'voter_phone' not in session:
        return redirect(url_for('index'))
    return render_template('already_voted.html', voter_name=session.get('voter_name'))

@app.route('/analytics')
def analytics():
    if not session.get('analytics_authenticated'):
        return redirect(url_for('analytics_login'))
    data = get_analytics_data()
    # Convert to plain dicts for JSON serialization in template
    analytics_plain = {}
    for cat_id, cat_data in data.items():
        analytics_plain[cat_id] = {
            'name': cat_data['name'],
            'nominees': [dict(nom) for nom in cat_data['nominees']]
        }
    return render_template('analytics.html', analytics=analytics_plain)

@app.route('/analytics_login', methods=['GET', 'POST'])
def analytics_login():
    if request.method == 'POST':
        password = request.form.get('password', '').strip()
        if password == 'zag2024':
            session['analytics_authenticated'] = True
            return redirect(url_for('analytics'))
        else:
            flash('Incorrect password. Access denied.', 'error')
    return render_template('analytics_login.html')

@app.route('/api/analytics')
def api_analytics():
    if not session.get('analytics_authenticated'):
        return jsonify({'error': 'Unauthorized'}), 401
    data = get_analytics_data()
    return jsonify(data)

@app.route('/favicon.ico')
def favicon():
    return send_from_directory(os.path.join(app.root_path, 'static', 'images'),
                               'logo.png', mimetype='image/png')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
