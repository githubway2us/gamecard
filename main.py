from flask import Flask, render_template, request, redirect, session, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_socketio import SocketIO, emit, join_room, leave_room
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SelectField, SubmitField
from wtforms.validators import DataRequired, Length
from dotenv import load_dotenv
import os, time, json, random, threading
from datetime import timedelta, datetime

# โหลด environment variables
load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY')
app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SESSION_COOKIE_SECURE'] = False  # เปลี่ยนเป็น True ถ้าใช้ HTTPS
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['JSON_AS_ASCII'] = False  # รองรับภาษาไทย
app.permanent_session_lifetime = timedelta(minutes=30)

db = SQLAlchemy(app)
bcrypt = Bcrypt(app)
socketio = SocketIO(app, async_mode='threading')

# โมเดลฐานข้อมูล
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    score = db.Column(db.Integer, default=0)
    char_class = db.Column(db.String(20), default='warrior')
    battles = db.relationship('Battle', backref='user', lazy=True)

class Battle(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    opponent = db.Column(db.String(50))
    result = db.Column(db.String(10))
    dmg_dealt = db.Column(db.Integer)
    dmg_taken = db.Column(db.Integer)
    battle_type = db.Column(db.String(10))
    timestamp = db.Column(db.DateTime, default=db.func.now())

# ฟอร์มลงทะเบียน
class RegisterForm(FlaskForm):
    username = StringField('ชื่อผู้ใช้', validators=[DataRequired(), Length(min=3, max=50)])
    password = PasswordField('รหัสผ่าน', validators=[DataRequired(), Length(min=6)])
    char_class = SelectField('คลาส', choices=[('warrior', 'นักรบ'), ('mage', 'นักเวท'), 
                                              ('tank', 'นักป้องกัน'), ('archer', 'นักธนู')])
    submit = SubmitField('ลงทะเบียน')

# สร้างฐานข้อมูล
with app.app_context():
    db.create_all()

# ข้อมูลทักษะ
class_skills = {
    "warrior": {"normal": {"atk": 15, "cooldown": 2}, "special": {"atk": 25, "cooldown": 5}},
    "mage": {"normal": {"atk": 20, "cooldown": 2}, "special": {"atk": 35, "cooldown": 6}},
    "tank": {"normal": {"atk": 7, "cooldown": 2}, "special": {"atk": 15, "cooldown": 4}},
    "archer": {"normal": {"atk": 12, "cooldown": 2}, "special": {"atk": 20, "cooldown": 5}}
}
base_stats = {
    "warrior": {"atk": 15, "def": 8},
    "mage": {"atk": 20, "def": 3},
    "tank": {"atk": 7, "def": 15},
    "archer": {"atk": 12, "def": 6}
}

# ตัวแปรสถานะ
online_users = set()
challenges = {}
battle_rooms = {}
pvp_states = {}
cooldowns = {}
match_queue = []
bots = []
death_timestamps = {}  # เก็บเวลาเมื่อผู้เล่นตาย
hp_states = {}  # เก็บ HP ปัจจุบันของผู้เล่น {username: hp}

# สุ่มบอท
def generate_bots():
    global bots
    bot_names = ['Bot_นักดาบ', 'Bot_จอมเวท', 'Bot_อัศวิน', 'Bot_นักธนู', 'Bot_โจรสลัด']
    bots = [
        {
            'name': f"{random.choice(bot_names)}{random.randint(1, 100)}",
            'atk': random.randint(5, 20),
            'def': random.randint(2, 15),
            'hp': random.randint(80, 120)
        } for _ in range(3)
    ]
    print(f"DEBUG: Generated bots: {[bot['name'] for bot in bots]}")

# ตรวจสอบสถานะการฟื้น
def check_revive_status(username):
    if username in death_timestamps:
        death_time = death_timestamps[username]
        current_time = time.time()
        if current_time - death_time >= 300:  # 5 นาที
            del death_timestamps[username]
            hp_states[username] = 100  # รีเซ็ต HP เมื่อฟื้น
            print(f"DEBUG: {username} revived, HP reset to 100")
            socketio.emit('player_revived', {'msg': 'คุณฟื้นแล้ว! HP กลับมาเต็ม'}, to=username)
            return {'is_dead': False, 'revive_time': None}
        else:
            revive_time = death_time + 300
            print(f"DEBUG: {username} is dead, revive in {revive_time - current_time} seconds")
            return {'is_dead': True, 'revive_time': revive_time}
    return {'is_dead': False, 'revive_time': None}

# ฟื้นฟู HP
def regenerate_hp():
    while True:
        for username in list(hp_states.keys()):
            if username not in battle_rooms and username not in death_timestamps:
                current_hp = hp_states.get(username, 100)
                if current_hp < 100:
                    new_hp = min(current_hp + 5, 100)
                    hp_states[username] = new_hp
                    print(f"DEBUG: {username} HP regenerated from {current_hp} to {new_hp}")
                    socketio.emit('hp_regen', {
                        'hp': new_hp,
                        'msg': f'HP ของคุณฟื้นฟู +{new_hp - current_hp}! ปัจจุบัน: {new_hp}'
                    }, to=username)
                else:
                    print(f"DEBUG: {username} HP already full ({current_hp})")
            else:
                print(f"DEBUG: {username} skipped HP regen (in battle: {username in battle_rooms}, dead: {username in death_timestamps})")
        time.sleep(10)

# เริ่ม thread สำหรับการฟื้นฟู HP
with app.app_context():
    hp_regen_thread = threading.Thread(target=regenerate_hp, daemon=True)
    hp_regen_thread.start()

# เรียกสุ่มบอทเมื่อเริ่มเซิร์ฟเวอร์
with app.app_context():
    generate_bots()

# ฟังก์ชันช่วย
def save_battle_result(user_id, opponent, result, dmg_dealt, dmg_taken, battle_type):
    battle = Battle(user_id=user_id, opponent=opponent, result=result, 
                    dmg_dealt=dmg_dealt, dmg_taken=dmg_taken, battle_type=battle_type)
    db.session.add(battle)
    db.session.commit()

def cleanup_battle(room_id, player1, player2):
    if room_id in pvp_states:
        del pvp_states[room_id]
    if player1 in battle_rooms:
        del battle_rooms[player1]
    if player2 in battle_rooms:
        del battle_rooms[player2]
    if player1 in challenges:
        del challenges[player1]

# เส้นทาง
@app.route('/register', methods=['GET', 'POST'])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        username = form.username.data
        password = form.password.data
        char_class = form.char_class.data
        
        if User.query.filter_by(username=username).first():
            flash('มีผู้ใช้นี้แล้ว', 'error')
            return render_template('register.html', form=form)
        
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
        new_user = User(username=username, password=hashed_password, char_class=char_class)
        db.session.add(new_user)
        db.session.commit()
        flash('ลงทะเบียนสำเร็จ กรุณาล็อกอิน', 'success')
        return redirect(url_for('login'))
    return render_template('register.html', form=form)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        
        if user and bcrypt.check_password_hash(user.password, password):
            session.permanent = True
            session['username'] = username
            session['char_class'] = user.char_class
            hp_states[username] = 100  # ตั้งค่า HP เริ่มต้น
            print(f"DEBUG: User {username} logged in, session: {session}, HP: 100")
            flash('ล็อกอินสำเร็จ', 'success')
            return redirect(url_for('index'))
        flash('ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง', 'error')
    return render_template('login.html')

@app.route('/logout')
def logout():
    username = session.get('username')
    if username:
        if username in death_timestamps:
            del death_timestamps[username]
        if username in hp_states:
            del hp_states[username]
    session.clear()
    print("DEBUG: Session cleared")
    flash('ออกจากระบบสำเร็จ', 'success')
    return redirect(url_for('login'))

@app.route('/')
def index():
    if 'username' not in session:
        print("DEBUG: No username in session, redirecting to login")
        return redirect(url_for('login'))
    user = User.query.filter_by(username=session['username']).first()
    if not user:
        print("DEBUG: User not found in database, clearing session")
        session.clear()
        return redirect(url_for('login'))
    return render_template('index.html', username=session['username'], user_class=user.char_class)

@app.route('/leaderboard')
def leaderboard():
    ranking = User.query.order_by(User.score.desc()).all()
    return render_template('leaderboard.html', ranking=ranking)

@app.route('/challenge')
def challenge():
    if 'username' not in session:
        print("DEBUG: No username in session for /challenge, redirecting to login")
        return redirect(url_for('login'))
    username = session['username']
    status = check_revive_status(username)
    if status['is_dead']:
        flash(f'คุณตาย! รอฟื้นใน {int(status["revive_time"] - time.time())} วินาที', 'error')
    print(f"DEBUG: Bots available: {[bot['name'] for bot in bots]}")
    return render_template('challenge.html', username=username, online_users=online_users, bots=bots)

# SocketIO Events
@socketio.on('check_death_status')
def handle_check_death_status():
    username = session['username']
    status = check_revive_status(username)
    emit('death_status', status)

@socketio.on('join_online')
def join_online(username):
    online_users.add(username)
    hp_states[username] = hp_states.get(username, 100)  # รักษา HP ถ้ามี
    generate_bots()
    print(f"DEBUG: User {username} joined online, HP: {hp_states[username]}, bots: {[bot['name'] for bot in bots]}")
    emit('challenge_status', {'msg': f'{username} เข้าสู่ระบบ'}, broadcast=True)

@socketio.on('disconnect')
def handle_disconnect():
    username = session.get('username')
    if username:
        online_users.discard(username)
        if username in match_queue:
            match_queue.remove(username)
        if username in battle_rooms:
            room_id = battle_rooms[username]
            players = list(pvp_states[room_id].keys())
            opponent = players[0] if players[1] == username else players[1]
            socketio.emit('battle_log', {'msg': f'{username} ออกจากการต่อสู้'}, room=room_id)
            socketio.emit('battle_result', {
                'result': 'win',
                'dmg_dealt': 0,
                'dmg_taken': 0,
                'opponent': username
            }, to=opponent)
            cleanup_battle(room_id, username, opponent)
        print(f"DEBUG: User {username} disconnected")
        socketio.emit('challenge_status', {'msg': f'{username} ออกจากระบบ'}, broadcast=True)

@socketio.on('join_queue')
def join_queue():
    username = session['username']
    status = check_revive_status(username)
    if status['is_dead']:
        emit('challenge_status', {'msg': f'คุณตาย! รอฟื้นใน {int(status["revive_time"] - time.time())} วินาที'})
        return
    if username not in match_queue:
        match_queue.append(username)
        print(f"DEBUG: User {username} joined queue")
        emit('challenge_status', {'msg': 'อยู่ในคิวหาคู่...'})
    
    if len(match_queue) >= 2:
        player1 = match_queue.pop(0)
        player2 = match_queue.pop(0)
        challenges[player1] = player2
        print(f"DEBUG: Matched {player1} vs {player2}")
        emit('challenge_request', {'challenger': player1}, to=player2)

@socketio.on('challenge')
def handle_challenge(data):
    username = session['username']
    status = check_revive_status(username)
    if status['is_dead']:
        emit('challenge_status', {'msg': f'คุณตาย! รอฟื้นใน {int(status["revive_time"] - time.time())} วินาที'})
        return
    opponent = data['opponent']
    challenger = username
    if opponent not in online_users:
        print(f"DEBUG: Opponent {opponent} not online")
        emit('challenge_status', {'msg': f'{opponent} ไม่ออนไลน์'})
        return
    if opponent in challenges.values():
        print(f"DEBUG: Opponent {opponent} already challenged")
        emit('challenge_status', {'msg': f'{opponent} กำลังถูกท้าต่อสู้'})
        return
    challenges[challenger] = opponent
    print(f"DEBUG: {challenger} challenged {opponent}")
    emit('challenge_status', {'msg': f'ส่งคำท้าไปยัง {opponent}'}, to=challenger)
    emit('challenge_request', {'challenger': challenger}, to=opponent)

@socketio.on('accept_challenge')
def accept_challenge(data):
    username = session['username']
    status = check_revive_status(username)
    if status['is_dead']:
        emit('challenge_status', {'msg': f'คุณตาย! รอฟื้นใน {int(status["revive_time"] - time.time())} วินาที'})
        return
    challenger = data['challenger']
    opponent = username
    if challenges.get(challenger) != opponent:
        print(f"DEBUG: Invalid challenge from {challenger} to {opponent}")
        emit('challenge_status', {'msg': 'คำท้าไม่ถูกต้อง'})
        return
    room_id = f'pvp_{challenger}_{opponent}'
    battle_rooms[challenger] = room_id
    battle_rooms[opponent] = room_id
    join_room(room_id)
    
    user1 = User.query.filter_by(username=challenger).first()
    user2 = User.query.filter_by(username=opponent).first()
    pvp_states[room_id] = {
        challenger: {"atk": base_stats[user1.char_class]["atk"], "def": base_stats[user1.char_class]["def"], "hp": hp_states.get(challenger, 100)},
        opponent: {"atk": base_stats[user2.char_class]["atk"], "def": base_stats[user2.char_class]["def"], "hp": hp_states.get(opponent, 100)}
    }
    cooldowns[challenger] = {"normal": 0, "special": 0}
    cooldowns[opponent] = {"normal": 0, "special": 0}
    print(f"DEBUG: Starting PvP battle {challenger} vs {opponent} in room {room_id}")
    socketio.emit('challenge_status', {'msg': f'เริ่มต่อสู้กับ {opponent}'}, to=challenger)
    socketio.emit('challenge_status', {'msg': f'เริ่มต่อสู้กับ {challenger}'}, to=opponent)
    socketio.emit('battle_log', {'msg': f'การต่อสู้ PvP ระหว่าง {challenger} และ {opponent} เริ่มขึ้น!'}, room=room_id)

@socketio.on('reject_challenge')
def reject_challenge(data):
    challenger = data['challenger']
    opponent = session['username']
    if challenges.get(challenger) == opponent:
        del challenges[challenger]
        print(f"DEBUG: {opponent} rejected challenge from {challenger}")
        socketio.emit('challenge_status', {'msg': f'{opponent} ปฏิเสธคำท้าของคุณ'}, to=challenger)
        socketio.emit('challenge_status', {'msg': f'คุณปฏิเสธคำท้าจาก {challenger}'}, to=opponent)

@socketio.on('challenge_bot')
def challenge_bot(data):
    username = session['username']
    status = check_revive_status(username)
    if status['is_dead']:
        emit('challenge_status', {'msg': f'คุณตาย! รอฟื้นใน {int(status["revive_time"] - time.time())} วินาที'})
        return
    bot_name = data['bot_name']
    if username in battle_rooms:
        print(f"DEBUG: User {username} already in a battle")
        emit('challenge_status', {'msg': 'คุณกำลังต่อสู้อยู่!'})
        return
    bot = next((b for b in bots if b['name'] == bot_name), None)
    if not bot:
        print(f"DEBUG: Bot {bot_name} not found, regenerating bots")
        generate_bots()
        bot = next((b for b in bots if b['name'] == bot_name), None)
        if not bot:
            emit('challenge_status', {'msg': f'บอท {bot_name} ไม่มีอยู่'})
            socketio.emit('update_bots', {'bots': bots}, broadcast=True)
            return
    
    room_id = f'bot_{username}_{bot_name}'
    battle_rooms[username] = room_id
    join_room(room_id)
    
    user = User.query.filter_by(username=username).first()
    pvp_states[room_id] = {
        username: {"atk": base_stats[user.char_class]["atk"], "def": base_stats[user.char_class]["def"], "hp": hp_states.get(username, 100)},
        bot_name: {"atk": bot['atk'], "def": bot['def'], "hp": bot['hp']}
    }
    cooldowns[username] = {"normal": 0, "special": 0}
    print(f"DEBUG: Starting battle with bot {bot_name} in room {room_id}")
    emit('challenge_status', {'msg': f'เริ่มต่อสู้กับ {bot_name}'})
    socketio.emit('update_bots', {'bots': bots}, broadcast=True)

@socketio.on('attack')
def handle_attack(data):
    username = session['username']
    status = check_revive_status(username)
    if status['is_dead']:
        emit('challenge_status', {'msg': f'คุณตาย! รอฟื้นใน {int(status["revive_time"] - time.time())} วินาที'})
        return
    move_type = data['type']
    room_id = battle_rooms.get(username)
    print(f"DEBUG: User {username} attacking with {move_type} in room {room_id}")
    if not room_id or room_id not in pvp_states:
        print(f"DEBUG: No battle found for {username}")
        emit('battle_log', {'msg': 'การต่อสู้สิ้นสุดแล้ว'})
        return
    
    state = pvp_states[room_id]
    players = list(state.keys())
    opponent = players[0] if players[1] == username else players[1]
    
    current_time = time.time()
    if username not in cooldowns or move_type not in cooldowns[username]:
        print(f"DEBUG: Invalid move {move_type} for {username}")
        emit('battle_log', {'msg': 'ท่าไม่ถูกต้อง'})
        return
    skill = class_skills[session['char_class']][move_type]
    if current_time - cooldowns[username][move_type] < skill['cooldown']:
        print(f"DEBUG: Move {move_type} on cooldown for {username}")
        emit('battle_log', {'msg': f'ท่า {move_type} ยังอยู่ในคูลดาวน์!'})
        return
    
    dmg = max(skill['atk'] - state[opponent]['def'], 1)
    state[opponent]['hp'] = max(state[opponent]['hp'] - dmg, 0)
    hp_states[opponent] = state[opponent]['hp']  # อัปเดต HP ทั่วไป
    cooldowns[username][move_type] = current_time
    print(f"DEBUG: {username} deals {dmg} damage to {opponent}")
    socketio.emit('battle_log', {'msg': f'{username} ใช้ {move_type} โจมตี {opponent} ทำ {dmg} ดาเมจ'}, room=room_id)
    
    socketio.emit('hp_update', {'player_hp': state[username]['hp'], 'enemy_hp': state[opponent]['hp']}, to=username)
    socketio.emit('hp_update', {'player_hp': state[opponent]['hp'], 'enemy_hp': state[username]['hp']}, to=opponent)
    
    if state[opponent]['hp'] <= 0:
        print(f"DEBUG: {username} wins against {opponent}")
        death_timestamps[opponent] = time.time()
        socketio.emit('battle_log', {'msg': f'{username} ชนะการต่อสู้!'}, room=room_id)
        socketio.emit('player_died', {
            'msg': f'คุณตาย! รอฟื้นใน 5 นาที',
            'revive_time': time.time() + 300
        }, to=opponent)
        user1 = User.query.filter_by(username=username).first()
        user2 = User.query.filter_by(username=opponent).first()
        user1.score += 15
        user2.score += 5
        save_battle_result(user1.id, opponent, 'win', dmg, 100 - state[username]['hp'], 'pvp')
        save_battle_result(user2.id, username, 'lose', 100 - max(state[opponent]['hp'], 0), dmg, 'pvp')
        db.session.commit()
        socketio.emit('battle_result', {
            'result': 'win',
            'dmg_dealt': dmg,
            'dmg_taken': 100 - state[username]['hp'],
            'opponent': opponent
        }, to=username)
        socketio.emit('battle_result', {
            'result': 'lose',
            'dmg_dealt': 100 - max(state[opponent]['hp'], 0),
            'dmg_taken': dmg,
            'opponent': username
        }, to=opponent)
        cleanup_battle(room_id, username, opponent)
        return
    
    print(f"DEBUG: HP update: {username}={state[username]['hp']}, {opponent}={state[opponent]['hp']}")

@socketio.on('attack_bot')
def attack_bot(data):
    username = session['username']
    status = check_revive_status(username)
    if status['is_dead']:
        emit('challenge_status', {'msg': f'คุณตาย! รอฟื้นใน {int(status["revive_time"] - time.time())} วินาที'})
        return
    move_type = data['type']
    room_id = battle_rooms.get(username)
    print(f"DEBUG: User {username} attacking with {move_type} in room {room_id}")
    if not room_id or room_id not in pvp_states:
        print(f"DEBUG: No battle found for {username}")
        emit('battle_log', {'msg': 'การต่อสู้สิ้นสุดแล้ว'})
        return
    
    state = pvp_states[room_id]
    bot_name = list(state.keys())[1] if list(state.keys())[0] == username else list(state.keys())[0]
    
    current_time = time.time()
    if username not in cooldowns or move_type not in cooldowns[username]:
        print(f"DEBUG: Invalid move {move_type} for {username}")
        emit('battle_log', {'msg': 'ท่าไม่ถูกต้อง'})
        return
    skill = class_skills[session['char_class']][move_type]
    if current_time - cooldowns[username][move_type] < skill['cooldown']:
        print(f"DEBUG: Move {move_type} on cooldown for {username}")
        emit('battle_log', {'msg': f'ท่า {move_type} ยังอยู่ในคูลดาวน์!'})
        return
    
    dmg = max(skill['atk'] - state[bot_name]['def'], 1)
    state[bot_name]['hp'] = max(state[bot_name]['hp'] - dmg, 0)
    cooldowns[username][move_type] = current_time
    print(f"DEBUG: {username} deals {dmg} damage to {bot_name}")
    socketio.emit('battle_log', {'msg': f'คุณใช้ {move_type} โจมตี {bot_name} ทำ {dmg} ดาเมจ'}, room=room_id)
    
    if state[bot_name]['hp'] <= 0:
        print(f"DEBUG: {username} wins against {bot_name}")
        socketio.emit('battle_log', {'msg': 'คุณชนะ!'}, room=room_id)
        user = User.query.filter_by(username=username).first()
        user.score += 12
        save_battle_result(user.id, bot_name, 'win', dmg, 100 - state[username]['hp'], 'bot')
        db.session.commit()
        socketio.emit('battle_result', {
            'result': 'win',
            'dmg_dealt': dmg,
            'dmg_taken': 100 - state[username]['hp']
        }, to=username)
        cleanup_battle(room_id, username, bot_name)
        generate_bots()
        socketio.emit('update_bots', {'bots': bots}, broadcast=True)
        return
    
    dmg = max(state[bot_name]['atk'] - state[username]['def'], 1)
    state[username]['hp'] = max(state[username]['hp'] - dmg, 0)
    hp_states[username] = state[username]['hp']  # อัปเดต HP ทั่วไป
    print(f"DEBUG: {bot_name} deals {dmg} damage to {username}")
    socketio.emit('battle_log', {'msg': f'{bot_name} โจมตีคุณ ทำ {dmg} ดาเมจ'}, room=room_id)
    
    if state[username]['hp'] <= 0:
        print(f"DEBUG: {username} loses against {bot_name}")
        death_timestamps[username] = time.time()
        socketio.emit('battle_log', {'msg': 'คุณแพ้...'}, room=room_id)
        socketio.emit('player_died', {
            'msg': f'คุณตาย! รอฟื้นใน 5 นาที',
            'revive_time': time.time() + 300
        }, to=username)
        user = User.query.filter_by(username=username).first()
        user.score += 3
        save_battle_result(user.id, bot_name, 'lose', 100 - max(state[username]['hp'], 0), dmg, 'bot')
        db.session.commit()
        socketio.emit('battle_result', {
            'result': 'lose',
            'dmg_dealt': 100 - max(state[username]['hp'], 0),
            'dmg_taken': dmg
        }, to=username)
        cleanup_battle(room_id, username, bot_name)
        generate_bots()
        socketio.emit('update_bots', {'bots': bots}, broadcast=True)
        return
    
    print(f"DEBUG: HP update: {username}={state[username]['hp']}, {bot_name}={state[bot_name]['hp']}")
    socketio.emit('hp_update', {'player_hp': state[username]['hp'], 'enemy_hp': state[bot_name]['hp']}, to=username)

@socketio.on('chat_message')
def handle_chat(data):
    username = session['username']
    message = data['message']
    room_id = battle_rooms.get(username)
    if room_id:
        print(f"DEBUG: Chat from {username}: {message}")
        socketio.emit('chat_message', {'username': username, 'message': message}, room=room_id)

@socketio.on('start_pve')
def start_pve():
    username = session['username']
    status = check_revive_status(username)
    if status['is_dead']:
        emit('challenge_status', {'msg': f'คุณตาย! รอฟื้นใน {int(status["revive_time"] - time.time())} วินาที'})
        return
    user = User.query.filter_by(username=username).first()
    room_id = f'pve_{username}'
    pvp_states[room_id] = {
        username: {"atk": base_stats[user.char_class]["atk"], "def": base_stats[user.char_class]["def"], "hp": hp_states.get(username, 100)},
        "enemy": {"atk": 8, "def": 3, "hp": 100}
    }
    cooldowns[username] = {"normal": 0, "special": 0}
    battle_rooms[username] = room_id
    join_room(room_id)
    print(f"DEBUG: Starting PvE battle for {username}")
    emit('battle_log', {'msg': 'เริ่มต่อสู้กับศัตรู!'})
    emit('hp_update', {'player_hp': pvp_states[room_id][username]['hp'], 'enemy_hp': pvp_states[room_id]['enemy']['hp']}, room=room_id)

@socketio.on('attack_pve')
def attack_pve(data):
    username = session['username']
    status = check_revive_status(username)
    if status['is_dead']:
        emit('challenge_status', {'msg': f'คุณตาย! รอฟื้นใน {int(status["revive_time"] - time.time())} วินาที'})
        return
    move_type = data['type']
    room_id = battle_rooms.get(username)
    print(f"DEBUG: User {username} attacking with {move_type} in PvE room {room_id}")
    if not room_id or room_id not in pvp_states:
        print(f"DEBUG: No PvE battle found for {username}")
        emit('battle_log', {'msg': 'การต่อสู้สิ้นสุดแล้ว'})
        return
    
    state = pvp_states[room_id]
    skill = class_skills[session['char_class']][move_type]
    current_time = time.time()
    if current_time - cooldowns[username][move_type] < skill['cooldown']:
        print(f"DEBUG: Move {move_type} on cooldown for {username}")
        emit('battle_log', {'msg': f'ท่า {move_type} ยังอยู่ในคูลดาวน์!'})
        return
    
    # ผู้เล่นโจมตีศัตรู
    dmg = max(skill['atk'] - state['enemy']['def'], 1)
    state['enemy']['hp'] = max(state['enemy']['hp'] - dmg, 0)
    cooldowns[username][move_type] = current_time
    print(f"DEBUG: {username} deals {dmg} damage to enemy")
    socketio.emit('battle_log', {'msg': f'คุณใช้ {move_type} โจมตีศัตรู ทำ {dmg} ดาเมจ'}, room=room_id)
    
    if state['enemy']['hp'] <= 0:
        print(f"DEBUG: {username} wins PvE battle")
        socketio.emit('battle_log', {'msg': 'คุณชนะ!'}, room=room_id)
        user = User.query.filter_by(username=username).first()
        user.score += 10
        save_battle_result(user.id, 'enemy', 'win', dmg, 100 - state[username]['hp'], 'pve')
        db.session.commit()
        socketio.emit('battle_result', {
            'result': 'win',
            'dmg_dealt': dmg,
            'dmg_taken': 100 - state[username]['hp']
        }, to=username)
        cleanup_battle(room_id, username, 'enemy')
        return
    
    # ศัตรูโจมตีผู้เล่น
    dmg = max(state['enemy']['atk'] - state[username]['def'], 1)
    state[username]['hp'] = max(state[username]['hp'] - dmg, 0)
    hp_states[username] = state[username]['hp']  # อัปเดต HP ทั่วไป
    print(f"DEBUG: Enemy deals {dmg} damage to {username}")
    socketio.emit('battle_log', {'msg': f'ศัตรูโจมตีคุณ ทำ {dmg} ดาเมจ'}, room=room_id)
    
    if state[username]['hp'] <= 0:
        print(f"DEBUG: {username} loses PvE battle")
        death_timestamps[username] = time.time()
        socketio.emit('battle_log', {'msg': 'คุณแพ้...'}, room=room_id)
        socketio.emit('player_died', {
            'msg': f'คุณตาย! รอฟื้นใน 5 นาที',
            'revive_time': time.time() + 300
        }, to=username)
        user = User.query.filter_by(username=username).first()
        user.score += 2
        save_battle_result(user.id, 'enemy', 'lose', 100 - max(state[username]['hp'], 0), dmg, 'pve')
        db.session.commit()
        socketio.emit('battle_result', {
            'result': 'lose',
            'dmg_dealt': 100 - max(state[username]['hp'], 0),
            'dmg_taken': dmg
        }, to=username)
        cleanup_battle(room_id, username, 'enemy')
        return
    
    # อัปเดต HP
    print(f"DEBUG: PvE HP update: {username}={state[username]['hp']}, enemy={state['enemy']['hp']}")
    socketio.emit('hp_update', {
        'player_hp': state[username]['hp'],
        'enemy_hp': state['enemy']['hp']
    }, room=room_id)

@socketio.on('refresh_bots')
def refresh_bots():
    generate_bots()
    print(f"DEBUG: Bots refreshed: {[bot['name'] for bot in bots]}")
    socketio.emit('update_bots', {'bots': bots}, broadcast=True)

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=6000, debug=True)