# Blackjack trainer (Pennsylvania rules)

Practice basic strategy and Hi-Lo card counting for standard Pennsylvania blackjack: the dealer
stands on soft 17, you can double after a split, you can surrender, and blackjack pays 3 to 2.
Practice chips only, no real money.

Run it with `pip install -r requirements.txt`, then `streamlit run app.py`.

- `app.py`: the screens
- `engine.py`: strategy, counting, odds and the table
- `browser_storage/`: keeps each visitor's progress in their own browser
- `test_*.py`: checks, run with `python -m pytest`
