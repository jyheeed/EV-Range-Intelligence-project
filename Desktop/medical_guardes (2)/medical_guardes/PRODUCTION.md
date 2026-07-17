Mise en production — étapes rapides

1. Créer un environnement virtuel et installer les dépendances:
   python -m venv .venv
   .\.venv\Scripts\activate
   pip install -r requirements.txt

2. Configurer variables d'environnement (exemple dans .env.example). Obligatoires:
   DJANGO_SECRET_KEY
   DJANGO_DEBUG (True/False)
   DJANGO_ALLOWED_HOSTS (ex: example.com,www.example.com)
   REDIS_URL (si utilisé)

3. Préparer la base de données:
   python manage.py migrate

4. Collecter les fichiers statiques:
   python manage.py collectstatic --noinput

5. Démarrer le serveur ASGI en production (daphne):
   daphne -b 0.0.0.0 -p 8000 config.asgi:application

Notes:
- Le projet utilise WhiteNoise pour servir les fichiers statiques en production.
- Pour une mise à l'échelle en temps réel, configurer REDIS_URL et un reverse-proxy (nginx).
