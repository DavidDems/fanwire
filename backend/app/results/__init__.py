"""The results scraper (ADR 0047): puts a game's final score on the schedule
tab the night it is played, from balldontlie's free tier. It runs on the
human's PC, not in the deployed app, and never touches the database.

From app.events it imports only app.events.dataset (the dataset's reading
rules): never app.events.models, the database or another module's service.
"""
