from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import math

# Инициализация приложения
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Импорт данных фильмов
from movies_data import movies


# ============================================
# МОДЕЛИ БАЗЫ ДАННЫХ
# ============================================

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    theme = db.Column(db.String(20), default='light')
    comments = db.relationship('Comment', backref='author', lazy=True, cascade='all, delete-orphan')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def repr(self):
        return f'<User {self.username}>'


class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    rating = db.Column(db.Integer, nullable=False)
    movie_id = db.Column(db.Integer, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def repr(self):
        return f'<Comment {self.id} by User {self.user_id}>'


class WatchLater(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    movie_id = db.Column(db.Integer, nullable=False)
    added_at = db.Column(db.DateTime, default=datetime.utcnow)

    def repr(self):
        return f'<WatchLater User:{self.user_id} Movie:{self.movie_id}>'


class Playlist(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    is_public = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    movies = db.relationship('PlaylistMovie', backref='playlist', lazy=True, cascade='all, delete-orphan')

    def repr(self):
        return f'<Playlist {self.name}>'


class PlaylistMovie(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    playlist_id = db.Column(db.Integer, db.ForeignKey('playlist.id'), nullable=False)
    movie_id = db.Column(db.Integer, nullable=False)
    added_at = db.Column(db.DateTime, default=datetime.utcnow)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# ============================================
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ============================================

def get_movie_stats(movie_id):
    """Получить статистику по фильму"""
    comments = Comment.query.filter_by(movie_id=movie_id).all()
    ratings = [c.rating for c in comments if c.rating]

    return {
        'comments_count': len(comments),
        'avg_rating': round(sum(ratings) / len(ratings), 1) if ratings else None,
        'ratings_count': len(ratings)
    }


# ============================================
# ОСНОВНЫЕ МАРШРУТЫ
# ============================================
# Главная страница
@app.route('/')
def index():
    search_query = request.args.get('search', '').strip()
    sort_by = request.args.get('sort', 'rating_desc')
    page = request.args.get('page', 1, type=int)
    per_page = 20

    # Фильтрация
    filtered_movies = movies
    if search_query:
        search_lower = search_query.lower()
        filtered_movies = [
            m for m in movies
            if search_lower in m['title'].lower() or search_lower in m['genre'].lower()
        ]

    # Добавляем статистику пользователей
    movies_with_stats = []
    for movie in filtered_movies:
        movie_copy = movie.copy()
        stats = get_movie_stats(movie['id'])
        movie_copy['user_rating'] = stats['avg_rating']
        movie_copy['comments_count'] = stats['comments_count']
        movies_with_stats.append(movie_copy)

    # Сортировка
    if sort_by == 'rating_desc':
        movies_with_stats.sort(key=lambda x: x['rating'], reverse=True)
    elif sort_by == 'rating_asc':
        movies_with_stats.sort(key=lambda x: x['rating'], reverse=False)
    elif sort_by == 'user_rating_desc':
        movies_with_stats.sort(key=lambda x: (x['user_rating'] or 0, x['rating']), reverse=True)
    elif sort_by == 'user_rating_asc':
        movies_with_stats.sort(key=lambda x: (x['user_rating'] or 10, x['rating']), reverse=False)
    elif sort_by == 'year_desc':
        movies_with_stats.sort(key=lambda x: x['year'], reverse=True)
    elif sort_by == 'year_asc':
        movies_with_stats.sort(key=lambda x: x['year'], reverse=False)
    elif sort_by == 'title_desc':
        movies_with_stats.sort(key=lambda x: x['title'], reverse=True)
    elif sort_by == 'title_asc':
        movies_with_stats.sort(key=lambda x: x['title'], reverse=False)

    # Пагинация
    total_movies = len(movies_with_stats)
    total_pages = math.ceil(total_movies / per_page)
    start = (page - 1) * per_page
    end = start + per_page
    paginated_movies = movies_with_stats[start:end]

    user_theme = current_user.theme if current_user.is_authenticated else 'light'

    return render_template('index.html',
                           movies=paginated_movies,
                           total_movies=total_movies,
                           current_page=page,
                           total_pages=total_pages,
                           search_query=search_query,
                           sort_by=sort_by,
                           user_theme=user_theme)


# API для живого поиска
@app.route('/api/search')
def api_search():
    query = request.args.get('q', '').strip().lower()

    if not query or len(query) < 2:
        return jsonify([])

    results = []
    for movie in movies:
        if query in movie['title'].lower() or query in movie['genre'].lower():
            stats = get_movie_stats(movie['id'])
            results.append({
                'id': movie['id'],
                'title': movie['title'],
                'year': movie['year'],
                'genre': movie['genre'],
                'rating': movie['rating'],
                'user_rating': stats['avg_rating']
            })
            if len(results) >= 5:
                break

    return jsonify(results)


# Детальная страница фильма
@app.route('/movie/<int:movie_id>')
def movie_detail(movie_id):
    # Находим фильм
    movie = None
    for m in movies:
        if m['id'] == movie_id:
            movie = m
            break

    if not movie:
        flash('Фильм не найден', 'error')
        return redirect(url_for('index'))

    # Получаем комментарии
    comments = Comment.query.filter_by(movie_id=movie_id).order_by(Comment.created_at.desc()).all()

    # Статистика
    stats = get_movie_stats(movie_id)

    user_theme = current_user.theme if current_user.is_authenticated else 'light'

    return render_template('movie_detail.html',
                           movie=movie,
                           comments=comments,
                           stats=stats,
                           user_theme=user_theme)


# ============================================
# РАБОТА С КОММЕНТАРИЯМИ
# ============================================

# Добавление комментария
@app.route('/movie/<int:movie_id>/comment', methods=['POST'])
@login_required
def add_comment(movie_id):
    # Проверяем существование фильма
    movie_exists = any(m['id'] == movie_id for m in movies)

    if not movie_exists:
        flash('Фильм не найден', 'error')
        return redirect(url_for('index'))

    # ПРОВЕРКА: пользователь уже оставлял отзыв?
    existing_comment = Comment.query.filter_by(
        movie_id=movie_id,
        user_id=current_user.id
    ).first()

    if existing_comment:
        flash('Вы уже оставляли отзыв на этот фильм. Можете удалить старый и оставить новый.', 'warning')
        return redirect(url_for('movie_detail', movie_id=movie_id))

    content = request.form.get('content', '').strip()
    rating = request.form.get('rating')

    if not content:
        flash('Комментарий не может быть пустым', 'error')
        return redirect(url_for('movie_detail', movie_id=movie_id))

    if not rating or not rating.isdigit() or int(rating) < 1 or int(rating) > 10:
        flash('Укажите оценку от 1 до 10', 'error')
        return redirect(url_for('movie_detail', movie_id=movie_id))

    try:
        comment = Comment(
            content=content,
            rating=int(rating),
            movie_id=movie_id,
            user_id=current_user.id
        )
        db.session.add(comment)
        db.session.commit()
        flash('Отзыв успешно добавлен!', 'success')
    except Exception as e:
        db.session.rollback()
        print(f"Ошибка: {e}")
        flash('Произошла ошибка при добавлении отзыва', 'error')

    return redirect(url_for('movie_detail', movie_id=movie_id))


# Удаление комментария
@app.route('/comment/<int:comment_id>/delete', methods=['POST'])
@login_required
def delete_comment(comment_id):
    comment = Comment.query.get_or_404(comment_id)

    if comment.user_id != current_user.id:
        flash('Вы не можете удалить чужой комментарий', 'error')
        return redirect(url_for('index'))

    from_profile = request.form.get('from_profile') == 'true'
    movie_id = comment.movie_id

    try:
        db.session.delete(comment)
        db.session.commit()
        flash('Комментарий удален', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Ошибка при удалении', 'error')

    if from_profile:
        return redirect(url_for('profile'))
    else:
        return redirect(url_for('movie_detail', movie_id=movie_id))


# ============================================
# ПРОФИЛЬ И НАСТРОЙКИ
# ============================================

# Профиль
@app.route('/profile')
@login_required
def profile():
    comments = Comment.query.filter_by(user_id=current_user.id).order_by(Comment.created_at.desc()).all()

    # Добавляем информацию о фильмах
    comments_with_movies = []
    for comment in comments:
        movie_info = next((m for m in movies if m['id'] == comment.movie_id), None)
        if movie_info:
            comments_with_movies.append({
                'comment': comment,
                'movie': movie_info
            })

    # Список "Смотреть позже"
    watch_later_items = WatchLater.query.filter_by(user_id=current_user.id).all()
    watch_later_with_movies = []
    for item in watch_later_items:
        movie_info = next((m for m in movies if m['id'] == item.movie_id), None)
        if movie_info:
            watch_later_with_movies.append({
                'id': item.id,
                'movie': movie_info
            })

    # Подборки пользователя
    playlists = Playlist.query.filter_by(user_id=current_user.id).all()

    return render_template('profile.html', user=current_user,
                           comments_with_movies=comments_with_movies,
                           watch_later=watch_later_with_movies,
                           playlists=playlists,
                           user_theme=current_user.theme)


# Смена темы
@app.route('/toggle-theme', methods=['POST'])
@login_required
def toggle_theme():
    new_theme = request.form.get('theme', 'light')
    if new_theme not in ['light', 'dark']:
        new_theme = 'light'

    current_user.theme = new_theme
    db.session.commit()

    return redirect(request.referrer or url_for('index'))


# ============================================
# СПИСКИ "СМОТРЕТЬ ПОЗЖЕ"
# ============================================

# Добавить в "Смотреть позже"
@app.route('/watchlater/add/<int:movie_id>', methods=['POST'])
@login_required
def add_to_watchlater(movie_id):
    movie_exists = any(m['id'] == movie_id for m in movies)
    if not movie_exists:
        flash('Фильм не найден', 'error')
        return redirect(url_for('index'))

    existing = WatchLater.query.filter_by(user_id=current_user.id, movie_id=movie_id).first()
    if existing:
        flash('Фильм уже в списке', 'warning')
    else:
        watch_later = WatchLater(user_id=current_user.id, movie_id=movie_id)
        db.session.add(watch_later)
        db.session.commit()
        flash('Добавлено в "Смотреть позже"', 'success')

    return redirect(request.referrer or url_for('index'))


# Удалить из "Смотреть позже"
@app.route('/watchlater/remove/<int:movie_id>', methods=['POST'])
@login_required
def remove_from_watchlater(movie_id):
    watch_later = WatchLater.query.filter_by(user_id=current_user.id, movie_id=movie_id).first()
    if watch_later:
        db.session.delete(watch_later)
        db.session.commit()
        flash('Удалено из списка', 'success')

    return redirect(request.referrer or url_for('profile'))


# ============================================
# РЕКОМЕНДАЦИИ
# ============================================

# Рекомендации
@app.route('/recommendations')
@login_required
def recommendations():
    # Получаем жанры фильмов, которые пользователь оценил высоко
    user_comments = Comment.query.filter_by(user_id=current_user.id).all()

    # Собираем жанры из высоко оцененных фильмов
    favorite_genres = {}
    for comment in user_comments:
        if comment.rating >= 8:
            movie = next((m for m in movies if m['id'] == comment.movie_id), None)
            if movie:
                genre = movie['genre']
                favorite_genres[genre] = favorite_genres.get(genre, 0) + 1

    # Находим самый популярный жанр
    if not favorite_genres:
        # Если нет оценок, показываем топ по рейтингу
        recommended = sorted(movies, key=lambda x: x['rating'], reverse=True)[:20]
    else:
        top_genre = max(favorite_genres, key=favorite_genres.get)
        # Фильмы этого жанра, которые пользователь не смотрел
        watched_ids = [c.movie_id for c in user_comments]
        recommended = [
            m for m in movies
            if m['genre'] == top_genre and m['id'] not in watched_ids
        ]
        recommended.sort(key=lambda x: x['rating'], reverse=True)
        recommended = recommended[:20]

    # Добавляем статистику
    movies_with_stats = []
    for movie in recommended:
        movie_copy = movie.copy()
        stats = get_movie_stats(movie['id'])
        movie_copy['user_rating'] = stats['avg_rating']
        movie_copy['comments_count'] = stats['comments_count']
        movies_with_stats.append(movie_copy)

    return render_template('recommendations.html',
                           movies=movies_with_stats,
                           user_theme=current_user.theme)


# ============================================
# ПОДБОРКИ
# ============================================
# Создать подборку
@app.route('/playlist/create', methods=['GET', 'POST'])
@login_required
def create_playlist():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        description = request.form.get('description', '').strip()
        is_public = request.form.get('is_public') == 'true'

        if not name:
            flash('Введите название подборки', 'error')
            return redirect(url_for('create_playlist'))

        playlist = Playlist(
            name=name,
            description=description,
            user_id=current_user.id,
            is_public=is_public
        )
        db.session.add(playlist)
        db.session.commit()

        flash('Подборка создана!', 'success')
        return redirect(url_for('profile'))

    return render_template('create_playlist.html', user_theme=current_user.theme)


# Добавить фильм в подборку
@app.route('/playlist/<int:playlist_id>/add/<int:movie_id>', methods=['POST'])
@login_required
def add_to_playlist(playlist_id, movie_id):
    playlist = Playlist.query.get_or_404(playlist_id)

    if playlist.user_id != current_user.id:
        flash('Это не ваша подборка', 'error')
        return redirect(url_for('index'))

    existing = PlaylistMovie.query.filter_by(playlist_id=playlist_id, movie_id=movie_id).first()
    if existing:
        flash('Фильм уже в подборке', 'warning')
    else:
        playlist_movie = PlaylistMovie(playlist_id=playlist_id, movie_id=movie_id)
        db.session.add(playlist_movie)
        db.session.commit()
        flash('Фильм добавлен в подборку', 'success')

    return redirect(request.referrer or url_for('index'))


# Просмотр подборки
@app.route('/playlist/<int:playlist_id>')
def view_playlist(playlist_id):
    playlist = Playlist.query.get_or_404(playlist_id)

    # Проверка доступа
    if not playlist.is_public and (not current_user.is_authenticated or playlist.user_id != current_user.id):
        flash('Эта подборка приватная', 'error')
        return redirect(url_for('index'))

    # Получаем фильмы
    playlist_movies = PlaylistMovie.query.filter_by(playlist_id=playlist_id).all()
    movie_ids = [pm.movie_id for pm in playlist_movies]

    playlist_movies_data = []
    for movie_id in movie_ids:
        movie = next((m for m in movies if m['id'] == movie_id), None)
        if movie:
            movie_copy = movie.copy()
            stats = get_movie_stats(movie['id'])
            movie_copy['user_rating'] = stats['avg_rating']
            movie_copy['comments_count'] = stats['comments_count']
            playlist_movies_data.append(movie_copy)

    user_theme = current_user.theme if current_user.is_authenticated else 'light'

    return render_template('playlist.html',
                           playlist=playlist,
                           movies=playlist_movies_data,
                           user_theme=user_theme)


# ============================================
# АВТОРИЗАЦИЯ
# ============================================

# Регистрация
@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        # Валидация
        if not username or not email or not password:
            flash('Все поля обязательны для заполнения', 'error')
            return redirect(url_for('register'))

        if len(username) < 3:
            flash('Имя пользователя должно быть не менее 3 символов', 'error')
            return redirect(url_for('register'))

        if len(password) < 6:
            flash('Пароль должен быть не менее 6 символов', 'error')
            return redirect(url_for('register'))

        if password != confirm_password:
            flash('Пароли не совпадают', 'error')
            return redirect(url_for('register'))

        # Проверка на существование пользователя
        if User.query.filter_by(username=username).first():
            flash('Пользователь с таким именем уже существует', 'error')
            return redirect(url_for('register'))

        if User.query.filter_by(email=email).first():
            flash('Email уже используется', 'error')
            return redirect(url_for('register'))

        # Создание пользователя
        try:
            user = User(username=username, email=email)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()

            flash('Регистрация успешна! Войдите в систему', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            db.session.rollback()
            print(f"Ошибка регистрации: {e}")
            flash('Произошла ошибка при регистрации', 'error')
            return redirect(url_for('register'))

    return render_template('register.html', user_theme='light')


# Вход
@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        remember = request.form.get('remember') == 'true'

        if not username or not password:
            flash('Заполните все поля', 'error')
            return redirect(url_for('login'))

        user = User.query.filter_by(username=username).first()

        if user and user.check_password(password):
            login_user(user, remember=remember)
            flash(f'Добро пожаловать, {user.username}!', 'success')

            next_page = request.args.get('next')
            return redirect(next_page if next_page else url_for('index'))
        else:
            flash('Неверное имя пользователя или пароль', 'error')
            return redirect(url_for('login'))

    return render_template('login.html', user_theme='light')


# Выход
@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Вы вышли из системы', 'success')
    return redirect(url_for('index'))


# ============================================
# АДМИНКА (ОПЦИОНАЛЬНО)
# ============================================

# Админ-панель
@app.route('/admin')
@login_required
def admin():
    # Проверка прав (измените на свое условие)
    if current_user.username != 'admin':
        flash('Доступ запрещен', 'error')
        return redirect(url_for('index'))

    return render_template('admin.html', movies=movies, user_theme=current_user.theme)


# Добавление фильма (админ)
@app.route('/admin/add', methods=['POST'])
@login_required
def admin_add_movie():
    if current_user.username != 'admin':
        flash('Доступ запрещен', 'error')
        return redirect(url_for('index'))

    title = request.form.get('title', '').strip()
    year = request.form.get('year', '')
    rating = request.form.get('rating', '')
    genre = request.form.get('genre', '').strip()
    trailer = request.form.get('trailer', '').strip()

    if not all([title, year, rating, genre]):
        flash('Заполните все обязательные поля', 'error')
        return redirect(url_for('admin'))

    try:
        year = int(year)
        rating = float(rating)

        if rating < 0 or rating > 10:
            flash('Рейтинг должен быть от 0 до 10', 'error')
            return redirect(url_for('admin'))

        # Находим максимальный ID
        new_id = max([m['id'] for m in movies]) + 1 if movies else 1

        new_movie = {
            'id': new_id,
            'title': title,
            'year': year,
            'rating': rating,
            'genre': genre,
            'trailer': trailer if trailer else ''
        }

        movies.append(new_movie)

        # Сохраняем в файл
        try:
            with open('movies_data.py', 'w', encoding='utf-8') as f:
                f.write('movies = [\n')
                for movie in movies:
                    f.write(f'    {movie},\n')
                f.write(']\n')
            flash('Фильм успешно добавлен!', 'success')
        except Exception as e:
            print(f"Ошибка записи в файл: {e}")
            flash('Фильм добавлен, но не сохранен в файл', 'warning')

    except ValueError:
        flash('Неверный формат данных', 'error')
    except Exception as e:
        print(f"Ошибка: {e}")
        flash('Произошла ошибка', 'error')

    return redirect(url_for('admin'))


# Удаление фильма (админ)
@app.route('/admin/delete/<int:movie_id>', methods=['POST'])
@login_required
def admin_delete_movie(movie_id):
    if current_user.username != 'admin':
        flash('Доступ запрещен', 'error')
        return redirect(url_for('index'))

    global movies
    movies = [m for m in movies if m['id'] != movie_id]

    # Сохраняем в файл
    try:
        with open('movies_data.py', 'w', encoding='utf-8') as f:
            f.write('movies = [\n')
            for movie in movies:
                f.write(f'    {movie},\n')
            f.write(']\n')

        # Удаляем связанные комментарии
        Comment.query.filter_by(movie_id=movie_id).delete()
        WatchLater.query.filter_by(movie_id=movie_id).delete()
        PlaylistMovie.query.filter_by(movie_id=movie_id).delete()
        db.session.commit()

        flash('Фильм удален', 'success')
    except Exception as e:
        db.session.rollback()
        print(f"Ошибка удаления: {e}")
        flash('Ошибка при удалении фильма', 'error')

    return redirect(url_for('admin'))


# ============================================
# ОБРАБОТЧИКИ ОШИБОК
# ============================================

@app.errorhandler(404)
def not_found_error(error):
    user_theme = current_user.theme if current_user.is_authenticated else 'light'
    return render_template('404.html', user_theme=user_theme), 404


@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    user_theme = current_user.theme if current_user.is_authenticated else 'light'
    return render_template('500.html', user_theme=user_theme), 500


# ============================================
# ЗАПУСК ПРИЛОЖЕНИЯ
# ============================================

if __name__ == '__main__':
    with app.app_context():
        # Создаём таблицы, если их нет
        db.create_all()

        # Создаём админа, если его нет
        admin = User.query.filter_by(username='admin').first()
        if not admin:
            admin = User(username='admin', email='admin@example.com')
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
            print("✅ Админ создан: admin / admin123")

    print("=" * 50)
    print("🎬 Сервер запущен!")
    print("📍 URL: http://127.0.0.1:5000")
    print("👤 Админ: admin / admin123")
    print("=" * 50)

    app.run(debug=True)
