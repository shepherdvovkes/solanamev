#!/usr/bin/env python3
"""
Test database connection
"""

import asyncio
import asyncpg
import os
from dotenv import load_dotenv

load_dotenv()

async def test_connection():
    try:
        conn = await asyncpg.connect(
            host=os.getenv('DB_HOST', 'localhost'),
            port=int(os.getenv('DB_PORT', 5432)),
            database=os.getenv('DB_NAME', 'solana_dashboard'),
            user=os.getenv('DB_USER', 'solana_user'),
            password=os.getenv('DB_PASSWORD', 'solana_password_2024')
        )
        
        result = await conn.fetchval('SELECT 1')
        print(f"✅ Connection successful! Result: {result}")
        
        await conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Connection failed: {e}")
        return False

if __name__ == "__main__":
    asyncio.run(test_connection())
