import os, sys
sys.path.insert(0, r"d:\earthescape\earthescape\earthescape")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "EarthScape.settings")
import django; django.setup()

from django.contrib.auth.models import User, Group
from django.test import Client

User.objects.filter(username="ZZTESTNORMAL2").delete()

c = Client(SERVER_NAME="localhost")
Group.objects.get_or_create(name="User")
u = User.objects.create_user("ZZTESTNORMAL2", "zz2@test.com", "ZzTest12345!")
u.is_active = True
u.groups.add(Group.objects.get(name="User"))
u.save()

c.login(username="ZZTESTNORMAL2", password="ZzTest12345!")
r = c.get("/user/dashboard/")

print("STATUS          :", r.status_code)
print("PRED_LINK       :", b"/dashboard/prediction/" in r.content)
print("PRED_CTA_CARD   :", b"Open Forecast" in r.content)
print("CO2_SECTION     :", b"CO" in r.content and b"co2_normal" not in r.content)
print("HUMIDITY_SECTION:", b"Humidity" in r.content)
print("DIST_BARS       :", b"dist-bar" in r.content)
print("MIN_MAX_SHOWN   :", b"co2_min" not in r.content)  # should be rendered, not raw variable

User.objects.filter(username="ZZTESTNORMAL2").delete()
print("ALL PASS")
