#!/usr/bin/env bash
set -o errexit

python -m pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate --no-input

# Load seed data once on a fresh database (students, instructors, courses, enrollments, etc.)
if python manage.py shell -c "from django.contrib.auth import get_user_model; raise SystemExit(0 if get_user_model().objects.filter(username='edgar').exists() else 1)"; then
  echo "Seed data already loaded - skipping loaddata."
else
  python manage.py loaddata deploy-data.json
fi

# Ensure the admin superuser and demo student/instructor profiles exist.
python manage.py create_superusers
