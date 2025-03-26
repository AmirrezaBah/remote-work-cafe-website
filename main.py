from flask import Flask, render_template, redirect, url_for, jsonify, flash, abort
from flask_bootstrap import Bootstrap5
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import Integer, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from flask_wtf import FlaskForm
from wtforms import StringField, SelectField, SubmitField, PasswordField
from wtforms.validators import DataRequired, URL, Length
import os
import random
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from flask_login import LoginManager, UserMixin, login_required, current_user, login_user, logout_user
from sqlalchemy.orm import relationship
from sqlalchemy import ForeignKey


app = Flask(__name__)
bootstrap = Bootstrap5(app)
login_manager = LoginManager()

def admin_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated or current_user.id != 1:
            return abort(403)
        return func(*args, **kwargs)
    return wrapper


class Base(DeclarativeBase):
  pass

db = SQLAlchemy(model_class=Base)

app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get('DB_URI', "sqlite:///all_cafes.db")
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY')
login_manager.init_app(app)

db.init_app(app)

admin_password = os.getenv('ADMIN_PASSWORD')

class LoginSignupForm(FlaskForm):
    username = StringField(label = 'Username: ', validators = [DataRequired()])
    password = StringField(label = 'Password: ', validators = [DataRequired(), Length(min = 8, max = 16)])
    confirm_password = PasswordField(label = 'Confirm Password: ', validators = [DataRequired(), Length(min = 8, max = 16)])
    login = SubmitField(label = 'Login / Signup 😊')


class SearchCafeForm(FlaskForm):
  location = StringField(label = 'Location:')
  find_cafe = SubmitField(label = 'Find Café!')


class AddCafeForm(FlaskForm):
  name = StringField('Name:', validators=[DataRequired()])
  map_url = StringField(label = 'URL On Google Maps:', validators = [DataRequired(), URL()])
  img_url = StringField(label = 'Image URL:', validators = [DataRequired(), URL()])
  location = StringField(label = 'Location (Neighborhood):', validators = [DataRequired()])
  has_socket = SelectField(label = 'Does the Café Have Power Outlets?', validators = [DataRequired()],
                           default = 'Yes', choices = [('Yes', '✅'), ('No', '❌')])
  has_toilet = SelectField(label = 'Does the Café Have Toilets?', validators = [DataRequired()],
                           default = 'Yes', choices = [('Yes', '✅'), ('No', '❌')])
  has_wifi = SelectField(label = 'Does the Café Offer Wi-Fi to Clients?', validators = [DataRequired()],
                           default = 'Yes', choices = [('Yes', '✅'), ('No', '❌')])
  can_take_calls = SelectField(label = 'Can the Café Take Calls?', validators = [DataRequired()],
                           default = 'Yes', choices = [('Yes', '✅'), ('No', '❌')])
  seats = StringField(label = 'How Many Seats Does the Café Have (E.G. 20-30, 50+)',
                      validators = [DataRequired()])
  coffee_price = StringField(label = 'Average Coffee Price: ', validators = [DataRequired()])
  submit = SubmitField(label = 'Add Café!')

class Cafe(db.Model):
  __tablename__ = 'cafes'
  id: Mapped[int] = mapped_column(Integer, primary_key=True)
  name: Mapped[str] = mapped_column(String(250), unique=True, nullable = False)
  map_url: Mapped[str] = mapped_column(String(500), unique = True, nullable = False)
  img_url: Mapped[str] = mapped_column(String(500))
  location: Mapped[str] = mapped_column(String(250), nullable = False)
  has_sockets: Mapped[str] = mapped_column(String(250), nullable = False)
  has_toilet: Mapped[str] = mapped_column(String(250), nullable = False)
  has_wifi: Mapped[str] = mapped_column(String(250), nullable = False)
  can_take_calls: Mapped[str] = mapped_column(String(250), nullable = False)
  seats: Mapped[str] = mapped_column(String(250), nullable = False)
  coffee_price: Mapped[str] = mapped_column(String(250), nullable = False)
  user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
  user: Mapped["User"] = relationship(back_populates="cafes")

  def create_dict(self):
    cafe_dictionary = {column.name: getattr(self, column.name) for column in self.__table__.columns}
    return cafe_dictionary

class User(db.Model, UserMixin):
    __tablename__ = 'users'
    id: Mapped[int] = mapped_column(Integer, primary_key = True)
    username: Mapped[str] = mapped_column(String(250), nullable = False, unique = True)
    password: Mapped[str] = mapped_column(String(500), nullable = False)
    cafes: Mapped[list["Cafe"]] = relationship(back_populates = "user")

@login_manager.user_loader
def load_user(user_id):
    return db.get_or_404(User, user_id)


with app.app_context():
  db.create_all()

def all_cafes_listed():
  result = db.session.execute(db.select(Cafe).order_by(Cafe.id))
  all_cafes = result.scalars().all()
  return all_cafes



@app.route('/')
def homepage():
  return render_template('index.html')

@app.route('/see-all-cafés')
def get_all_cafes():
  return render_template('all_cafes.html', cafes = all_cafes_listed())

@app.route('/add-new-cafe', methods = ['GET', 'POST'])
@login_required
def add_new_cafe():
  add_form = AddCafeForm()
  if add_form.validate_on_submit():
      new_cafe = Cafe(name = add_form.name.data, map_url = add_form.map_url.data, img_url = add_form.img_url.data,
                    location = add_form.location.data, has_sockets = add_form.has_socket.data,
                    has_toilet = add_form.has_toilet.data, has_wifi = add_form.has_wifi.data,
                    can_take_calls = add_form.can_take_calls.data, seats = add_form.seats.data,
                    coffee_price = add_form.coffee_price.data, user = current_user)
      db.session.add(new_cafe)
      db.session.commit()
      return redirect(url_for('get_all_cafes'))
  return render_template('add_new_cafe_update.html', form = add_form)

@app.route('/find-random-cafe')
def find_random_cafe():
  all_cafes = all_cafes_listed()
  random_cafe = random.choice(all_cafes)
  return jsonify(cafe =random_cafe.create_dict())

@app.route('/search-cafe', methods = ['GET', 'POST'])
def search_cafe():
  search_cafe_form = SearchCafeForm()
  if search_cafe_form.validate_on_submit():
    if search_cafe_form.location.data == '':
        flash(message = 'Please Input Location to Search!😊☕')
    else:
      result = db.session.execute(db.select(Cafe).where(Cafe.location == search_cafe_form.location.data))
      all_cafes = result.scalars().all()
      print(all_cafes)
      if not all_cafes:
        flash(f"Sorry! We Don't Have Any Café in {search_cafe_form.location.data} in our Database Right Now.😢"
              f"<a href = {url_for('add_new_cafe')}>Add New Cafés Now!</a>")
      else:
        return jsonify(cafes = {cafe.name: cafe.create_dict() for cafe in all_cafes})
  return render_template('search_cafe.html', form = search_cafe_form)

@app.route('/delete-cafe/<int:cafe_id>')
@admin_required
def delete_cafe(cafe_id):
    cafe_to_delete = db.get_or_404(Cafe, cafe_id)
    db.session.delete(cafe_to_delete)
    db.session.commit()
    return redirect(url_for('get_all_cafes'))



@app.route('/signup', methods = ['GET', 'POST'])
def signup():
    signup_form = LoginSignupForm()
    if signup_form.validate_on_submit():
        username = signup_form.username.data
        password = signup_form.password.data
        confirm_password = signup_form.confirm_password.data
        user_already_exist = db.session.execute(db.select(User).where(User.username == username)).scalar()
        if password != confirm_password:
            flash("Password & Confirmation Don't Match.☹️ "
                  "Please Try Again")
        else:
            hashed_password = generate_password_hash(password, 'pbkdf2:sha1', 10)
            if user_already_exist is not None:
                flash(f"This Username Has Already Been Registered.😊 "
                      f"<a href = {url_for('login')}>Login Now</a> "
                      f"or Choose Another Username.")
            else:
                # noinspection PyArgumentList
                new_user = User(username = username, password = hashed_password)
                db.session.add(new_user)
                db.session.commit()
                login_user(new_user)
                return redirect(url_for('homepage'))
    return render_template('signup.html', form = signup_form)

@app.route('/login', methods = ['GET', 'POST'])
def login():
    login_form = LoginSignupForm()
    if login_form.validate_on_submit():
        username = login_form.username.data
        password = login_form.password.data
        confirm_password = login_form.confirm_password.data
        user_account = db.session.execute(db.select(User).where(User.username == username)).scalar()
        if password != confirm_password:
            flash("Password & Confirmation Don't Match.☹️ "
                  "Please Try Again")
        else:
            if not user_account:
                flash(f'The Username is Not Registered to any Accounts.😢 '
                      f'<a href = {url_for("signup")}>Signup Now</a> '
                      f'or Try Again.')
            else:
                password_is_correct = check_password_hash(pwhash = user_account.password, password = password)
                if password_is_correct:
                    login_user(user_account)
                    return redirect(url_for('homepage'))
                else:
                    flash('Password Incorrect!☹️ Please Try Again.')
    return render_template('login.html', form = login_form)

@app.route('/update-cafe/<int:cafe_id>', methods=["GET", "POST"])
@login_required
def update_cafe(cafe_id):
    cafe_to_modify = db.get_or_404(Cafe, cafe_id)
    update_form = AddCafeForm(name = cafe_to_modify.name, map_url = cafe_to_modify.map_url,
                              img_url = cafe_to_modify.img_url, location = cafe_to_modify.location,
                              has_socket = cafe_to_modify.has_sockets, has_toilet = cafe_to_modify.has_toilet,
                              has_wifi = cafe_to_modify.has_wifi, can_take_calls = cafe_to_modify.can_take_calls,
                              seats = cafe_to_modify.seats, coffee_price = cafe_to_modify.coffee_price)
    if update_form.validate_on_submit():
        cafe_to_modify.name = update_form.name.data
        cafe_to_modify.map_url = update_form.map_url.data
        cafe_to_modify.img_url = update_form.img_url.data
        cafe_to_modify.location = update_form.location.data
        cafe_to_modify.has_sockets = update_form.has_socket.data
        cafe_to_modify.has_toilet = update_form.has_toilet.data
        cafe_to_modify.has_wifi = update_form.has_wifi.data
        cafe_to_modify.can_take_calls = update_form.can_take_calls.data
        cafe_to_modify.seats = update_form.seats.data
        cafe_to_modify.coffee_price = update_form.coffee_price.data
        cafe_to_modify.user = current_user
        db.session.commit()
        return redirect(url_for('get_all_cafes'))
    return render_template('add_new_cafe_update.html', form = update_form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('homepage'))





if __name__ == '__main__':
  app.run(debug = True)