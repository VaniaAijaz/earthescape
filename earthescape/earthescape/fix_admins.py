"""
One-time script: extra superusers ko demote karta hai.

Run:  .venv\Scripts\python.exe fix_admins.py

- Pehle saare superusers list karta hai (dry run info).
- 'admin' ke ilawa kisi bhi user ka is_superuser/is_staff False karta deta hai.
- 'admin' user exist nahi karta to kuch nahi badalta, sirf list dikhata hai.
"""
import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "EarthScape.settings")
django.setup()

from django.contrib.auth.models import User

superusers = list(User.objects.filter(is_superuser=True))

print("Current superusers:")
for u in superusers:
    print(f"  id={u.id}  username={u.username}  email={u.email}")

admin = User.objects.filter(username="admin", is_superuser=True).first()

if not admin:
    print("\nNo 'admin' superuser found — kuch change NAHI kiya.")
else:
    count = 0
    for u in superusers:
        if u.username != "admin":
            u.is_superuser = False
            u.is_staff = False
            u.save()
            count += 1
            print(f"Demoted: {u.username} (id={u.id})")

    if count == 0:
        print("\nSirf 'admin' hi superuser hai, koi change nahi karna pada.")
    else:
        print(f"\n{count} user(s) demote ho gaye. Admin dashboard ab 1 dikhayega.")

print("Final superusers:",
      list(User.objects.filter(is_superuser=True).values_list("username", flat=True)))
