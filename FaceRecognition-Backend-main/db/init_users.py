"""Create a tenant and admin interactively after applying SQLDDL.sql."""
import os
from pathlib import Path
from getpass import getpass
import psycopg2
from dotenv import load_dotenv
from passlib.context import CryptContext

def main():
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
    code = input("Tenant code: ").strip()
    name = input("Tenant name: ").strip()
    user = input("Admin username: ").strip()
    password = getpass("Admin password: ")
    if not code or not name or not user or len(password) < 12:
        raise SystemExit("Tenant/name/user required; password must be at least 12 characters.")
    password_hash = CryptContext(schemes=["bcrypt"]).hash(password)
    with psycopg2.connect(host=os.getenv("DB_HOST","localhost"), port=os.getenv("DB_PORT","5432"),
                          dbname=os.getenv("DB_NAME","postgres"), user=os.getenv("DB_USER","postgres"),
                          password=os.getenv("DB_PASS","")) as conn:
        with conn.cursor() as cur:
            cur.execute("""INSERT INTO tenants (tenant_code,name) VALUES (%s,%s)
                        ON CONFLICT (tenant_code) DO UPDATE SET name=EXCLUDED.name RETURNING id""",(code,name))
            tenant_id=cur.fetchone()[0]
            cur.execute("""INSERT INTO users (tenant_id,username,password_hash) VALUES (%s,%s,%s)
                        ON CONFLICT (tenant_id,username) DO NOTHING""",(tenant_id,user,password_hash))
            if not cur.rowcount:
                print("User already exists; password unchanged.")
    print("Tenant/admin setup finished.")

if __name__ == "__main__":
    main()
