# Swipe News

אפליקציה אישית לקריאת חדשות עסקיות בהחלקות, בסגנון טינדר.

- `scripts/fetch.py`: אוסף כתבות חדשות מפידי RSS (גלובס, אייס, TheMarker, גיקטיים). רץ בלי AI ובלי טוקנים.
- `SUMMARIZE.md`: הוראות הסיכום. משימה מתוזמנת של Claude Code מסכמת לפיהן את הכתבות החדשות כל שעה.
- `scripts/merge.py`: ממזג את הסיכומים לתוך `docs/data/articles.json`.
- `docs/`: האפליקציה עצמה (PWA). מתארחת ב-GitHub Pages ואפשר להתקין אותה במסך הבית בטלפון.
- מקורות: `sources.json`.
