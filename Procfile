web: python manage.py migrate --noinput && python manage.py seed_eventflow && daphne -b 0.0.0.0 -p $PORT eventflow.asgi:application
