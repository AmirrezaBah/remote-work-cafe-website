"""Flask application for a community-maintained work-friendly café directory."""

import os
import random
import secrets
from urllib.parse import urlsplit

from flask import Flask, abort, current_app, flash, jsonify, redirect, render_template, url_for
from flask_bootstrap import Bootstrap5
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import FlaskForm, CSRFProtect
from sqlalchemy import ForeignKey, Integer, String, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from werkzeug.security import generate_password_hash, check_password_hash
from wtforms import StringField, SelectField, SubmitField, PasswordField
from wtforms.validators import DataRequired, EqualTo, Length, ValidationError


class Base(DeclarativeBase):
    pass


db = SQLAlchemy(model_class=Base)
login_manager = LoginManager()
login_manager.login_view = 'login'


class Cafe(db.Model):
    __tablename__ = 'cafes'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(250), unique=True, nullable=False)
    map_url: Mapped[str] = mapped_column(String(500), unique=True, nullable=False)
    img_url: Mapped[str] = mapped_column(String(500))
    location: Mapped[str] = mapped_column(String(250), nullable=False)
    has_sockets: Mapped[str] = mapped_column(String(250), nullable=False)
    has_toilet: Mapped[str] = mapped_column(String(250), nullable=False)
    has_wifi: Mapped[str] = mapped_column(String(250), nullable=False)
    can_take_calls: Mapped[str] = mapped_column(String(250), nullable=False)
    seats: Mapped[str] = mapped_column(String(250), nullable=False)
    coffee_price: Mapped[str] = mapped_column(String(250), nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    user: Mapped["User"] = relationship(back_populates='cafes')

    def create_dict(self):
        return {column.name: getattr(self, column.name)
                for column in self.__table__.columns if column.name != 'user_id'}


class User(db.Model, UserMixin):
    __tablename__ = 'users'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(250), nullable=False, unique=True)
    password: Mapped[str] = mapped_column(String(500), nullable=False)
    cafes: Mapped[list["Cafe"]] = relationship(back_populates='user')


@login_manager.user_loader
def load_user(user_id):
    try:
        return db.session.get(User, int(user_id))
    except (ValueError, TypeError):
        return None


def is_admin():
    return (current_user.is_authenticated and
            current_user.id == current_app.config['ADMIN_USER_ID'])


def can_edit(cafe):
    return current_user.is_authenticated and (current_user.id == cafe.user_id or is_admin())


def safe_url(value):
    if not value or any(char.isspace() or ord(char) < 32 for char in value):
        return False
    try:
        parsed = urlsplit(value)
        return bool(parsed.scheme.lower() in ('http', 'https') and parsed.hostname
                    and not parsed.username and not parsed.password)
    except ValueError:
        return False


def http_url(form, field):
    if not safe_url(field.data):
        raise ValidationError('Enter an HTTP or HTTPS URL without credentials.')


def trimmed(value):
    return value.strip() if isinstance(value, str) else value


class LoginForm(FlaskForm):
    username = StringField('Username', filters=[trimmed], validators=[DataRequired(), Length(max=250)])
    password = PasswordField('Password', validators=[DataRequired(), Length(max=128)])
    submit = SubmitField('Login')


class SignupForm(LoginForm):
    password = PasswordField('Password', validators=[DataRequired(), Length(min=8, max=128)])
    confirm_password = PasswordField('Confirm password', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Sign up')


class SearchCafeForm(FlaskForm):
    location = StringField('Location', filters=[trimmed], validators=[DataRequired(), Length(max=250)])
    find_cafe = SubmitField('Find Café')


def cafe_field(label, maximum=250, url=False):
    validators = [DataRequired(), Length(max=maximum)]
    if url:
        validators.append(http_url)
    return StringField(label, filters=[trimmed], validators=validators)


def yes_no(label):
    return SelectField(label, choices=[('Yes', 'Yes'), ('No', 'No')], validators=[DataRequired()])


class AddCafeForm(FlaskForm):
    name = cafe_field('Name')
    map_url = cafe_field('Google Maps URL', 500, True)
    img_url = cafe_field('Image URL', 500, True)
    location = cafe_field('Location (neighborhood)')
    has_socket = yes_no('Power outlets')
    has_toilet = yes_no('Toilets')
    has_wifi = yes_no('Wi-Fi')
    can_take_calls = yes_no('Suitable for calls')
    seats = cafe_field('Number of seats (e.g. 20–30 or 50+)')
    coffee_price = cafe_field('Average coffee price')
    submit = SubmitField('Save café')


def cafe_values(form):
    return dict(name=form.name.data, map_url=form.map_url.data, img_url=form.img_url.data,
                location=form.location.data, has_sockets=form.has_socket.data,
                has_toilet=form.has_toilet.data, has_wifi=form.has_wifi.data,
                can_take_calls=form.can_take_calls.data, seats=form.seats.data,
                coffee_price=form.coffee_price.data)


def create_app(config=None):
    app = Flask(__name__)
    admin_id = os.getenv('ADMIN_USER_ID', '').strip()
    app.config.update(
        SECRET_KEY=os.getenv('SECRET_KEY') or secrets.token_hex(32),
        SQLALCHEMY_DATABASE_URI=os.getenv('DB_URI', 'sqlite:///all_cafes.db'),
        ADMIN_USER_ID=int(admin_id) if admin_id.isdecimal() and int(admin_id) > 0 else None,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE='Lax',
        SESSION_COOKIE_SECURE=os.getenv('SESSION_COOKIE_SECURE', '').lower() in ('1', 'true', 'yes'),
    )
    if config:
        app.config.update(config)
    db.init_app(app)
    login_manager.init_app(app)
    Bootstrap5(app)
    CSRFProtect(app)

    @app.context_processor
    def permissions():
        return dict(is_admin=is_admin, can_edit=can_edit, safe_url=safe_url)

    def commit_cafe():
        try:
            db.session.commit()
            return True
        except IntegrityError:
            db.session.rollback()
            flash('A café with that name or map URL already exists.')
            return False

    @app.route('/')
    def homepage():
        return render_template('index.html')

    @app.route('/see-all-cafés')
    def get_all_cafes():
        cafes = db.session.scalars(db.select(Cafe).order_by(Cafe.id)).all()
        return render_template('all_cafes.html', cafes=cafes)

    @app.route('/add-new-cafe', methods=['GET', 'POST'])
    @login_required
    def add_new_cafe():
        form = AddCafeForm()
        if form.validate_on_submit():
            db.session.add(Cafe(user_id=current_user.id, **cafe_values(form)))
            if commit_cafe():
                return redirect(url_for('get_all_cafes'))
        return render_template('add_new_cafe_update.html', form=form, editing=False)

    @app.route('/find-random-cafe')
    def find_random_cafe():
        cafes = db.session.scalars(db.select(Cafe)).all()
        if not cafes:
            return jsonify(message='No cafés have been added yet.'), 404
        return jsonify(cafe=random.choice(cafes).create_dict())

    @app.route('/search-cafe', methods=['GET', 'POST'])
    def search_cafe():
        form = SearchCafeForm()
        if form.validate_on_submit():
            cafes = db.session.scalars(db.select(Cafe).where(
                func.lower(Cafe.location) == form.location.data.lower()).order_by(Cafe.id)).all()
            if cafes:
                return jsonify(cafes={cafe.name: cafe.create_dict() for cafe in cafes})
            flash('No cafés found in that location.')
        return render_template('search_cafe.html', form=form)

    @app.post('/delete-cafe/<int:cafe_id>')
    @login_required
    def delete_cafe(cafe_id):
        if not is_admin():
            abort(403)
        db.session.delete(db.get_or_404(Cafe, cafe_id))
        db.session.commit()
        return redirect(url_for('get_all_cafes'))

    @app.route('/signup', methods=['GET', 'POST'])
    def signup():
        if current_user.is_authenticated:
            return redirect(url_for('homepage'))
        form = SignupForm()
        if form.validate_on_submit():
            user = User(username=form.username.data, password=generate_password_hash(form.password.data))
            db.session.add(user)
            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash('Username already registered.')
            else:
                login_user(user)
                return redirect(url_for('homepage'))
        return render_template('signup.html', form=form)

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for('homepage'))
        form = LoginForm()
        if form.validate_on_submit():
            user = db.session.scalar(db.select(User).where(User.username == form.username.data))
            if user is not None and check_password_hash(user.password, form.password.data):
                if not user.password.startswith('scrypt:'):
                    user.password = generate_password_hash(form.password.data)
                    db.session.commit()
                login_user(user)
                return redirect(url_for('homepage'))
            flash('Invalid username or password.')
        return render_template('login.html', form=form)

    @app.route('/update-cafe/<int:cafe_id>', methods=['GET', 'POST'])
    @login_required
    def update_cafe(cafe_id):
        cafe = db.get_or_404(Cafe, cafe_id)
        if not can_edit(cafe):
            abort(403)
        form = AddCafeForm(obj=cafe, has_socket=cafe.has_sockets)
        if form.validate_on_submit():
            for key, value in cafe_values(form).items():
                setattr(cafe, key, value)
            if commit_cafe():
                return redirect(url_for('get_all_cafes'))
        return render_template('add_new_cafe_update.html', form=form, editing=True)

    @app.post('/logout')
    @login_required
    def logout():
        logout_user()
        return redirect(url_for('homepage'))

    with app.app_context():
        db.create_all()
        configured_admin = app.config['ADMIN_USER_ID']
        if configured_admin is not None and db.session.get(User, configured_admin) is None:
            raise RuntimeError('ADMIN_USER_ID must identify an existing account.')
    return app


if __name__ == '__main__':
    create_app().run()
