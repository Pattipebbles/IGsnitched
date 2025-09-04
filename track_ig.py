#!/usr/bin/env python3
"""
Instagram follower/following tracker using Instaloader and SQLAlchemy.
Tracks changes in followers/following for public Instagram accounts.
"""

import os
import sys
import argparse
from datetime import datetime
import sqlalchemy as sa
from sqlalchemy import text, MetaData, Table, Column, Integer, String, DateTime, CheckConstraint
from sqlalchemy.sql import select, insert, update, delete
import instaloader
from contextlib import contextmanager

# Database setup
DATABASE_URL = os.environ.get('DATABASE_URL')
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL environment variable not set")

engine = sa.create_engine(DATABASE_URL)
metadata = MetaData()

# Define tables
ig_accounts = Table(
    'ig_accounts', metadata,
    Column('id', Integer, primary_key=True, autoincrement=True),
    Column('username', String, unique=True, nullable=False)
)

ig_follow_edges = Table(
    'ig_follow_edges', metadata,
    Column('account_id', Integer, nullable=False),
    Column('who', String, nullable=False), 
    Column('kind', String, nullable=False),
    CheckConstraint("kind IN ('following', 'followers')", name='kind_check'),
    sa.PrimaryKeyConstraint('account_id', 'who', 'kind')
)

ig_follow_events = Table(
    'ig_follow_events', metadata,
    Column('id', Integer, primary_key=True, autoincrement=True),
    Column('account_id', Integer, nullable=False),
    Column('event', String, nullable=False),
    Column('who', String, nullable=False),
    Column('created_at', DateTime, nullable=False, default=datetime.utcnow)
)

@contextmanager
def get_db_connection():
    """Context manager for database connections"""
    conn = engine.connect()
    try:
        yield conn
    finally:
        conn.close()

def create_tables():
    """Create database tables if they don't exist"""
    metadata.create_all(engine)
    print("Database tables created/verified")

def get_or_create_account(conn, username):
    """Get account ID or create new account record"""
    # Check if account exists
    result = conn.execute(
        select(ig_accounts.c.id).where(ig_accounts.c.username == username)
    ).fetchone()
    
    if result:
        return result[0]
    
    # Create new account
    result = conn.execute(
        insert(ig_accounts).values(username=username).returning(ig_accounts.c.id)
    )
    account_id = result.fetchone()[0]
    conn.commit()
    print(f"Created new account record for '{username}' with ID {account_id}")
    return account_id

def get_current_edges(conn, account_id, kind):
    """Get current edges from database for account"""
    result = conn.execute(
        select(ig_follow_edges.c.who).where(
            (ig_follow_edges.c.account_id == account_id) & 
            (ig_follow_edges.c.kind == kind)
        )
    )
    return set(row[0] for row in result)

def update_edges_and_events(conn, account_id, kind, new_usernames):
    """Update edges and record events for changes"""
    current_usernames = get_current_edges(conn, account_id, kind)
    new_usernames = set(new_usernames)
    
    # Calculate changes
    gained = new_usernames - current_usernames
    lost = current_usernames - new_usernames
    
    # Record events for gained
    for username in gained:
        event_type = f"gained_{kind[:-1]}" if kind == 'followers' else f"gained_{kind[:-3]}ing"
        conn.execute(
            insert(ig_follow_events).values(
                account_id=account_id,
                event=event_type,
                who=username,
                created_at=datetime.utcnow()
            )
        )
    
    # Record events for lost
    for username in lost:
        event_type = f"lost_{kind[:-1]}" if kind == 'followers' else f"lost_{kind[:-3]}ing"
        conn.execute(
            insert(ig_follow_events).values(
                account_id=account_id,
                event=event_type,
                who=username,
                created_at=datetime.utcnow()
            )
        )
    
    # Remove old edges
    conn.execute(
        delete(ig_follow_edges).where(
            (ig_follow_edges.c.account_id == account_id) & 
            (ig_follow_edges.c.kind == kind)
        )
    )
    
    # Insert new edges
    for username in new_usernames:
        conn.execute(
            insert(ig_follow_edges).values(
                account_id=account_id,
                who=username,
                kind=kind
            )
        )
    
    conn.commit()
    
    return len(gained), len(lost), len(new_usernames)

def fetch_instagram_data(username, fetch_followers=True, fetch_following=True):
    """Fetch followers/following data using Instaloader"""
    print(f"Fetching data for @{username}...")
    
    L = instaloader.Instaloader()
    
    try:
        profile = instaloader.Profile.from_username(L.context, username)
        
        results = {}
        
        if fetch_followers:
            print("Fetching followers...")
            followers = []
            try:
                for follower in profile.get_followers():
                    followers.append(follower.username)
                    if len(followers) >= 1000:  # Limit for demo
                        print(f"Limited to first {len(followers)} followers for demo")
                        break
                results['followers'] = followers
                print(f"Fetched {len(followers)} followers")
            except Exception as e:
                print(f"Error fetching followers: {e}")
                results['followers'] = []
        
        if fetch_following:
            print("Fetching following...")
            following = []
            try:
                for followee in profile.get_followees():
                    following.append(followee.username)
                    if len(following) >= 1000:  # Limit for demo
                        print(f"Limited to first {len(following)} following for demo")
                        break
                results['following'] = following
                print(f"Fetched {len(following)} following")
            except Exception as e:
                print(f"Error fetching following: {e}")
                results['following'] = []
        
        return results
        
    except Exception as e:
        print(f"Error fetching profile data: {e}")
        return {'followers': [], 'following': []}

def track_account(username, fetch_followers=True, fetch_following=True):
    """Main tracking function for an Instagram account"""
    create_tables()
    
    with get_db_connection() as conn:
        # Get or create account
        account_id = get_or_create_account(conn, username)
        
        # Fetch current data from Instagram
        ig_data = fetch_instagram_data(username, fetch_followers, fetch_following)
        
        results = {}
        
        # Process followers
        if fetch_followers and 'followers' in ig_data:
            gained, lost, total = update_edges_and_events(
                conn, account_id, 'followers', ig_data['followers']
            )
            results['followers'] = {'gained': gained, 'lost': lost, 'total': total}
        
        # Process following
        if fetch_following and 'following' in ig_data:
            gained, lost, total = update_edges_and_events(
                conn, account_id, 'following', ig_data['following']
            )
            results['following'] = {'gained': gained, 'lost': lost, 'total': total}
        
        return results

def main():
    parser = argparse.ArgumentParser(description='Track Instagram followers/following')
    parser.add_argument('username', help='Instagram username to track')
    parser.add_argument('--followers-only', action='store_true', 
                       help='Only track followers')
    parser.add_argument('--following-only', action='store_true',
                       help='Only track following')
    
    args = parser.parse_args()
    
    # Determine what to fetch
    fetch_followers = not args.following_only
    fetch_following = not args.followers_only
    
    try:
        results = track_account(args.username, fetch_followers, fetch_following)
        
        # Print summary
        print(f"\n--- Tracking Summary for @{args.username} ---")
        
        if 'followers' in results:
            r = results['followers']
            print(f"Followers: now={r['total']} +{r['gained']} -{r['lost']}")
        
        if 'following' in results:
            r = results['following']
            print(f"Following: now={r['total']} +{r['gained']} -{r['lost']}")
            
    except Exception as e:
        print(f"Error tracking account: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()