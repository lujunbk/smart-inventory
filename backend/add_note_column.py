from database import engine
from sqlalchemy import text

def migrate():
    with engine.connect() as conn:
        try:
            conn.execute(text('ALTER TABLE users ADD COLUMN note VARCHAR(255)'))
            conn.commit()
            print('Column note added successfully')
        except Exception as e:
            print(f'Error: {e}')

if __name__ == '__main__':
    migrate()
