# To run this script, you need to have Werkzeug installed.
# If you don't have it, run: pip install Werkzeug

from werkzeug.security import generate_password_hash

# The password you want to hash.
password_to_hash = "$69@2001"

# Generate the password hash using the default (and secure) method.
# This is the same method your User model uses.
hashed_password = generate_password_hash(password_to_hash)

# Print the resulting hash.
# You can copy this output and paste it directly into the 'password_hash'
# column of your 'user' table in your database.
print("Password:", password_to_hash)
print("Generated Hash:", hashed_password)

