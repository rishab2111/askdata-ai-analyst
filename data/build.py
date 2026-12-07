"""One command to (re)build the database:  python -m data.build"""

from data import clean_load, generate_raw

if __name__ == "__main__":
    generate_raw.main()
    clean_load.main()
