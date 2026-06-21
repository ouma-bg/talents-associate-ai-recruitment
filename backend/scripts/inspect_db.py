import os
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from app.models.entities import Candidate, AIMatchingResult, JobOffer
from app.core.config import settings

def main():
    engine = create_engine(settings.postgres_dsn)
    with Session(engine) as db:
        print("Candidates in DB:")
        candidates = db.scalars(select(Candidate)).all()
        for c in candidates:
            print(f"ID: {c.id} (type: {type(c.id)}) - Name: {c.first_name} {c.last_name}")
            
        print("\nMatching Results in DB:")
        results = db.scalars(select(AIMatchingResult)).all()
        for r in results:
            print(f"ID: {r.id} - Candidate ID: {r.candidate_id} (type: {type(r.candidate_id)}) - Score: {r.score}")

        print("\nJob Offers in DB:")
        jobs = db.scalars(select(JobOffer)).all()
        for j in jobs:
            print(f"ID: {j.id} - Title: {j.title}")

if __name__ == "__main__":
    main()
