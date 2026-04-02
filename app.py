from flask import Flask, request, jsonify, render_template, redirect, url_for, flash
from config import Config
from models import db, User, Event, Registration
from datetime import datetime

app = Flask(__name__)
app.config.from_object(Config)
app.secret_key = 'your-secret-key-change-this'
db.init_app(app)

# Store current user in session
from flask import session

def get_current_user():
    user_id = session.get('user_id')
    if user_id:
        return User.query.get(user_id)
    return None

def require_admin(f):
    """Decorator to require admin role"""
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        current_user = get_current_user()
        if not current_user or current_user.role != 'Admin':
            flash('Access denied. Admin access required.', 'danger')
            return redirect(url_for('home'))
        return f(*args, **kwargs)
    return decorated_function

# Create tables
with app.app_context():
    db.create_all()
    
    # Create a test user if it doesn't exist
    test_user = User.query.filter_by(email='test@example.com').first()
    if not test_user:
        test_user = User(
            name='Demo User',
            email='test@example.com',
            password='demo123',
            role='User'
        )
        db.session.add(test_user)
        db.session.commit()
    
    # Create a test admin if it doesn't exist
    test_admin = User.query.filter_by(email='admin@example.com').first()
    if not test_admin:
        test_admin = User(
            name='Admin User',
            email='admin@example.com',
            password='admin123',
            role='Admin'
        )
        db.session.add(test_admin)
        db.session.commit()

# Home Route
@app.route('/', methods=['GET'])
def home():
    events_count = Event.query.count()
    users_count = User.query.count()
    registrations_count = Registration.query.count()
    events = Event.query.limit(6).all()
    return render_template('index.html', events_count=events_count, users_count=users_count, 
                         registrations_count=registrations_count, events=events)

# Events Page
@app.route('/events', methods=['GET'])
def events_page():
    events = Event.query.all()
    return render_template('events.html', events=events)

# Event Details
@app.route('/event/<int:event_id>', methods=['GET'])
def event_detail(event_id):
    event = Event.query.get_or_404(event_id)
    current_user = get_current_user()
    user_registered = False
    if current_user:
        user_registered = Registration.query.filter_by(
            user_id=current_user.id, 
            event_id=event_id
        ).first() is not None
    registrations_count = Registration.query.filter_by(event_id=event_id).count()
    return render_template('event_detail.html', event=event, user_registered=user_registered, 
                         current_user=current_user, registrations_count=registrations_count)

# User Registration
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        try:
            name = request.form['name']
            email = request.form['email']
            password = request.form['password']
            role = request.form.get('role', 'User')
            
            # Check if email already exists
            existing_user = User.query.filter_by(email=email).first()
            if existing_user:
                flash('Email already registered!', 'danger')
                return redirect(url_for('register'))
            
            user = User(
                name=name,
                email=email,
                password=password,
                role=role
            )
            db.session.add(user)
            db.session.commit()
            
            # Log the user in
            session['user_id'] = user.id
            session['user_name'] = user.name
            session['user_role'] = user.role
            
            flash(f'Welcome {user.name}! Registration successful!', 'success')
            return redirect(url_for('home'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error: {str(e)}', 'danger')
    
    return render_template('register.html')

# User Login
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        try:
            email = request.form['email']
            password = request.form['password']
            
            user = User.query.filter_by(email=email, password=password).first()
            if user:
                session['user_id'] = user.id
                session['user_name'] = user.name
                session['user_role'] = user.role
                flash(f'Welcome back, {user.name}!', 'success')
                return redirect(url_for('home'))
            else:
                flash('Invalid email or password!', 'danger')
        except Exception as e:
            flash(f'Error: {str(e)}', 'danger')
    
    return render_template('login.html')

# Logout
@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully!', 'success')
    return redirect(url_for('home'))

# Register for Event
@app.route('/register_event/<int:event_id>', methods=['POST'])
def register_event(event_id):
    current_user = get_current_user()
    
    if not current_user:
        flash('Please login first to register for an event!', 'warning')
        return redirect(url_for('login'))
    
    event = Event.query.get_or_404(event_id)
    
    # Check if already registered
    existing_registration = Registration.query.filter_by(
        user_id=current_user.id,
        event_id=event_id
    ).first()
    
    if existing_registration:
        flash('You are already registered for this event!', 'warning')
        return redirect(url_for('event_detail', event_id=event_id))
    
    try:
        registration = Registration(
            user_id=current_user.id,
            event_id=event_id,
            registration_date=datetime.utcnow()
        )
        db.session.add(registration)
        db.session.commit()
        flash(f'Successfully registered for {event.title}!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error registering: {str(e)}', 'danger')
    
    return redirect(url_for('event_detail', event_id=event_id))

# My Registrations
@app.route('/my_registrations')
def my_registrations():
    current_user = get_current_user()
    
    if not current_user:
        flash('Please login to view your registrations!', 'warning')
        return redirect(url_for('login'))
    
    registrations = Registration.query.filter_by(user_id=current_user.id).all()
    events = []
    for reg in registrations:
        event = Event.query.get(reg.event_id)
        if event:
            events.append({
                'registration': reg,
                'event': event
            })
    
    return render_template('my_registrations.html', events=events, current_user=current_user)

# Cancel Registration
@app.route('/cancel_registration/<int:registration_id>', methods=['POST'])
def cancel_registration(registration_id):
    current_user = get_current_user()
    
    if not current_user:
        flash('Please login first!', 'warning')
        return redirect(url_for('login'))
    
    registration = Registration.query.get_or_404(registration_id)
    
    if registration.user_id != current_user.id:
        flash('Unauthorized action!', 'danger')
        return redirect(url_for('home'))
    
    try:
        event_title = Event.query.get(registration.event_id).title
        db.session.delete(registration)
        db.session.commit()
        flash(f'Cancelled registration for {event_title}', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error: {str(e)}', 'danger')
    
    return redirect(url_for('my_registrations'))

# ADMIN ROUTES

# Admin Dashboard
@app.route('/admin')
@require_admin
def admin_dashboard():
    current_user = get_current_user()
    total_events = Event.query.count()
    total_users = User.query.count()
    total_registrations = Registration.query.count()
    recent_events = Event.query.order_by(Event.id.desc()).limit(5).all()
    recent_registrations = Registration.query.order_by(Registration.registration_date.desc()).limit(5).all()
    
    return render_template('admin/dashboard.html', 
                         total_events=total_events,
                         total_users=total_users,
                         total_registrations=total_registrations,
                         recent_events=recent_events,
                         recent_registrations=recent_registrations,
                         current_user=current_user)

# Admin - Manage All Events
@app.route('/admin/events')
@require_admin
def admin_events():
    current_user = get_current_user()
    events = Event.query.all()
    return render_template('admin/manage_events.html', events=events, current_user=current_user)

# Admin - Edit Event
@app.route('/admin/event/<int:event_id>/edit', methods=['GET', 'POST'])
@require_admin
def admin_edit_event(event_id):
    event = Event.query.get_or_404(event_id)
    
    if request.method == 'POST':
        try:
            event.title = request.form['title']
            event.description = request.form['description']
            event.event_date = request.form['event_date']
            event.venue = request.form['venue']
            event.fees = float(request.form['fees'])
            event.total_seats = int(request.form['total_seats'])
            
            db.session.commit()
            flash('Event updated successfully!', 'success')
            return redirect(url_for('admin_events'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error: {str(e)}', 'danger')
    
    return render_template('admin/edit_event.html', event=event)

# Admin - Delete Event
@app.route('/admin/event/<int:event_id>/delete', methods=['POST'])
@require_admin
def admin_delete_event(event_id):
    event = Event.query.get_or_404(event_id)
    event_title = event.title
    
    try:
        # Delete all registrations for this event
        Registration.query.filter_by(event_id=event_id).delete()
        db.session.delete(event)
        db.session.commit()
        flash(f'Event "{event_title}" deleted successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error: {str(e)}', 'danger')
    
    return redirect(url_for('admin_events'))

# Admin - View Event Attendees
@app.route('/admin/event/<int:event_id>/attendees')
@require_admin
def admin_event_attendees(event_id):
    event = Event.query.get_or_404(event_id)
    registrations = Registration.query.filter_by(event_id=event_id).all()
    
    attendees = []
    for reg in registrations:
        user = User.query.get(reg.user_id)
        if user:
            attendees.append({
                'registration': reg,
                'user': user
            })
    
    return render_template('admin/event_attendees.html', event=event, attendees=attendees)

# Admin - Manage All Users
@app.route('/admin/users')
@require_admin
def admin_users():
    current_user = get_current_user()
    users = User.query.all()
    return render_template('admin/manage_users.html', users=users, current_user=current_user)

# Admin - Edit User
@app.route('/admin/user/<int:user_id>/edit', methods=['GET', 'POST'])
@require_admin
def admin_edit_user(user_id):
    user = User.query.get_or_404(user_id)
    
    if request.method == 'POST':
        try:
            user.name = request.form['name']
            user.email = request.form['email']
            user.role = request.form['role']
            
            db.session.commit()
            flash('User updated successfully!', 'success')
            return redirect(url_for('admin_users'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error: {str(e)}', 'danger')
    
    return render_template('admin/edit_user.html', user=user)

# Admin - Delete User
@app.route('/admin/user/<int:user_id>/delete', methods=['POST'])
@require_admin
def admin_delete_user(user_id):
    if user_id == session.get('user_id'):
        flash('Cannot delete your own account!', 'danger')
        return redirect(url_for('admin_users'))
    
    user = User.query.get_or_404(user_id)
    user_name = user.name
    
    try:
        # Delete all registrations for this user
        Registration.query.filter_by(user_id=user_id).delete()
        db.session.delete(user)
        db.session.commit()
        flash(f'User "{user_name}" deleted successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error: {str(e)}', 'danger')
    
    return redirect(url_for('admin_users'))

# Admin - View User Registrations
@app.route('/admin/user/<int:user_id>/registrations')
@require_admin
def admin_user_registrations(user_id):
    user = User.query.get_or_404(user_id)
    registrations = Registration.query.filter_by(user_id=user_id).all()
    
    events_registered = []
    for reg in registrations:
        event = Event.query.get(reg.event_id)
        if event:
            events_registered.append({
                'registration': reg,
                'event': event
            })
    
    return render_template('admin/user_registrations.html', user=user, events=events_registered)

# Admin - Analytics
@app.route('/admin/analytics')
@require_admin
def admin_analytics():
    current_user = get_current_user()
    
    total_events = Event.query.count()
    total_users = User.query.count()
    total_registrations = Registration.query.count()
    
    # Get events with registration counts
    events_with_counts = []
    for event in Event.query.all():
        reg_count = Registration.query.filter_by(event_id=event.id).count()
        events_with_counts.append({
            'event': event,
            'registration_count': reg_count,
            'percentage': (reg_count / event.total_seats * 100) if event.total_seats > 0 else 0
        })
    
    # Sort by registration count
    events_with_counts.sort(key=lambda x: x['registration_count'], reverse=True)
    
    # Admin and User counts
    admin_count = User.query.filter_by(role='Admin').count()
    user_count = User.query.filter_by(role='User').count()
    
    return render_template('admin/analytics.html',
                         total_events=total_events,
                         total_users=total_users,
                         total_registrations=total_registrations,
                         admin_count=admin_count,
                         user_count=user_count,
                         events_with_counts=events_with_counts,
                         current_user=current_user)

# Add Event Page
@app.route('/add_event', methods=['GET', 'POST'])
def add_event():
    current_user = get_current_user()
    
    if not current_user:
        flash('Please login to create an event!', 'warning')
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        try:
            event = Event(
                title=request.form['title'],
                description=request.form['description'],
                event_date=request.form['event_date'],
                venue=request.form['venue'],
                fees=float(request.form['fees']),
                total_seats=int(request.form['total_seats'])
            )
            db.session.add(event)
            db.session.commit()
            flash('Event Added Successfully!', 'success')
            return redirect(url_for('events_page'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error: {str(e)}', 'danger')
    return render_template('add_event.html')

# API: Get All Events (JSON)
@app.route('/api/events', methods=['GET'])
def api_get_events():
    events = Event.query.all()
    result = []
    for e in events:
        result.append({
            "id": e.id,
            "title": e.title,
            "venue": e.venue,
            "fees": e.fees,
            "event_date": e.event_date.isoformat() if e.event_date else None
        })
    return jsonify(result)

# API: Add Event (JSON)
@app.route('/api/add_event', methods=['POST'])
def api_add_event():
    try:
        data = request.json
        event = Event(
            title=data['title'],
            description=data['description'],
            event_date=data['event_date'],
            venue=data['venue'],
            fees=data['fees'],
            total_seats=data['total_seats']
        )
        db.session.add(event)
        db.session.commit()
        return jsonify({"message": "Event Added Successfully", "event_id": event.id}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 400

if __name__ == "__main__":
    app.run(debug=True)