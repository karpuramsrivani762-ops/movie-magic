"""
Movie Magic - Smart Movie Ticket Booking System
Backend powered by Python Flask and AWS Boto3 (DynamoDB, SNS, IAM, EC2 ready).
"""

from datetime import datetime, timezone
from decimal import Decimal
import json
import os
import uuid

try:
    import boto3
    from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError
except ImportError:
    boto3 = None

    class BotoCoreError(Exception):
        pass

    class ClientError(Exception):
        response = {"Error": {"Code": ""}}

    class NoCredentialsError(Exception):
        pass
from flask import Flask, jsonify, redirect, render_template, request, send_from_directory, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass


# ---------------------------------------------------------------------------
# Application & AWS Configuration
# ---------------------------------------------------------------------------
app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "movie-magic-dev-secret-change-in-prod")

AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
MOVIE_MAGIC_MODE = os.getenv("MOVIE_MAGIC_MODE", "auto").lower()  # auto | aws | local

USERS_TABLE_NAME = os.getenv("DYNAMODB_USERS_TABLE", "MovieMagic_Users")
MOVIES_TABLE_NAME = os.getenv("DYNAMODB_MOVIES_TABLE", "MovieMagic_Movies")
SHOWTIMES_TABLE_NAME = os.getenv("DYNAMODB_SHOWTIMES_TABLE", "MovieMagic_Showtimes")
BOOKINGS_TABLE_NAME = os.getenv("DYNAMODB_BOOKINGS_TABLE", "MovieMagic_Bookings")
SNS_TOPIC_ARN = os.getenv("SNS_TOPIC_ARN", "").strip()

ROWS = ["A", "B", "C", "D", "E", "F"]
COLS = list(range(1, 11))
VIP_ROWS = {"E", "F"}
CONVENIENCE_FEE_PER_TICKET = 30


# ---------------------------------------------------------------------------
# Sample Seed Data (Used to initialize empty DynamoDB tables or local mode)
# ---------------------------------------------------------------------------
SAMPLE_MOVIES = [
    {
        "movie_id": "mov-101",
        "title": "Nebula Horizon",
        "genre": "Sci-Fi",
        "language": "English",
        "duration_mins": 148,
        "rating": "PG-13",
        "imdb_score": "8.7",
        "release_year": 2026,
        "description": (
            "When a deep-space relay picks up a rhythmic signal from a dying star, "
            "a crew of astrophysicists races across a collapsing wormhole to decode "
            "humanity's oldest cosmic message."
        ),
        "cast": ["Aria Vance", "Marcus Chen", "Elena Rostova"],
        "is_trending": True,
        "smart_tags": ["mind-bending", "imax-worthy", "space", "epic"],
        "accent_color": "#f59e0b",
        "posterUrl": "/public/images/nebula_horizon.jpg",
        "image": "/public/images/nebula_horizon.jpg",
        "gradient": "linear-gradient(135deg, #0f172a 0%, #1e1b4b 55%, #b45309 100%)",
    },
    {
        "movie_id": "mov-102",
        "title": "Midnight Velocity",
        "genre": "Action",
        "language": "English",
        "duration_mins": 132,
        "rating": "PG-13",
        "imdb_score": "8.2",
        "release_year": 2026,
        "description": (
            "An ex-telemetry engineer is pulled back into an underground neon street "
            "circuit across Tokyo to recover stolen autonomous hypercar firmware before dawn."
        ),
        "cast": ["Devon Cole", "Kenji Sato", "Sora Takahashi"],
        "is_trending": True,
        "smart_tags": ["adrenaline", "dolby-atmos", "high-octane", "thriller"],
        "accent_color": "#ef4444",
        "posterUrl": "/public/images/midnight_velocity.jpg",
        "image": "/public/images/midnight_velocity.jpg",
        "gradient": "linear-gradient(135deg, #18181b 0%, #450a0a 55%, #dc2626 100%)",
    },
    {
        "movie_id": "mov-103",
        "title": "The Glass Sonata",
        "genre": "Drama",
        "language": "English",
        "duration_mins": 124,
        "rating": "PG",
        "imdb_score": "8.5",
        "release_year": 2026,
        "description": (
            "A prodigy cellist losing her hearing collaborates with an acoustic architect "
            "to design a concert hall where music can be felt through light and vibration."
        ),
        "cast": ["Clara Bennett", "Julian Thorne", "Nadia Malik"],
        "is_trending": False,
        "smart_tags": ["heartfelt", "award-buzz", "inspiring", "musical"],
        "accent_color": "#38bdf8",
        "posterUrl": "/public/images/the_glass_sonata.jpg",
        "image": "/public/images/the_glass_sonata.jpg",
        "gradient": "linear-gradient(135deg, #0c4a6e 0%, #1e293b 55%, #0284c7 100%)",
    },
    {
        "movie_id": "mov-104",
        "title": "Shadow Protocol",
        "genre": "Thriller",
        "language": "English",
        "duration_mins": 139,
        "rating": "R",
        "imdb_score": "8.4",
        "release_year": 2026,
        "description": (
            "After an encrypted satellite goes dark over Zurich, an intelligence analyst "
            "discovers every suspect in the briefing room shares the exact same alibi."
        ),
        "cast": ["Liam Mercer", "Freya Lindqvist", "Omar Sharif"],
        "is_trending": True,
        "smart_tags": ["mystery", "suspense", "twist", "crime"],
        "accent_color": "#a855f7",
        "posterUrl": "/public/images/shadow_protocol.jpg",
        "image": "/public/images/shadow_protocol.jpg",
        "gradient": "linear-gradient(135deg, #09090b 0%, #3b0764 55%, #7e22ce 100%)",
    },
    {
        "movie_id": "mov-105",
        "title": "Cloud Nine Bistro",
        "genre": "Comedy",
        "language": "English",
        "duration_mins": 112,
        "rating": "PG",
        "imdb_score": "7.9",
        "release_year": 2026,
        "description": (
            "Two rival pastry chefs accidentally book the same historic rooftop kitchen "
            "for opening night and must fake a partnership when a Michelin critic walks in."
        ),
        "cast": ["Maya Lin", "Theo Laurent", "Samira Patel"],
        "is_trending": False,
        "smart_tags": ["feel-good", "date-night", "laughs", "lighthearted"],
        "accent_color": "#10b981",
        "posterUrl": "/public/images/cloud_nine_bistro.jpg",
        "image": "/public/images/cloud_nine_bistro.jpg",
        "gradient": "linear-gradient(135deg, #064e3b 0%, #1e293b 55%, #059669 100%)",
    },
    {
        "movie_id": "mov-106",
        "title": "Chronicles of Aethelgard",
        "genre": "Fantasy",
        "language": "English",
        "duration_mins": 156,
        "rating": "PG-13",
        "imdb_score": "8.8",
        "release_year": 2026,
        "description": (
            "When the floating citadels begin drifting toward the storm sea, a young "
            "cartographer unlocks a clockwork compass pointing to a forgotten realm."
        ),
        "cast": ["Rowan Hale", "Lyra Sterling", "Gideon Voss"],
        "is_trending": True,
        "smart_tags": ["epic", "imax-worthy", "adventure", "family"],
        "accent_color": "#f97316",
        "posterUrl": "/public/images/chronicles_of_aethelgard.jpg",
        "image": "/public/images/chronicles_of_aethelgard.jpg",
        "gradient": "linear-gradient(135deg, #1c1917 0%, #431407 55%, #ea580c 100%)",
    },
    {
        "movie_id": "mov-107",
        "title": "Deccan Express",
        "genre": "Action",
        "language": "English",
        "duration_mins": 142,
        "rating": "UA",
        "imdb_score": "8.1",
        "release_year": 2026,
        "description": (
            "When a high-speed sleeper train between Hyderabad and Chennai loses its brakes, "
            "a retired railway engineer races to clear the tracks ahead."
        ),
        "cast": ["Vikram Rao", "Meera Nair", "Arjun Dev"],
        "is_trending": False,
        "smart_tags": ["train", "thriller", "high-speed", "imax"],
        "accent_color": "#f97316",
        "posterUrl": "/public/images/posters/deccan-express.jpg",
        "image": "/public/images/posters/deccan-express.jpg",
        "gradient": "linear-gradient(135deg, #1a0b2e 0%, #7c1d26 55%, #ea580c 100%)",
    },
    {
        "movie_id": "mov-108",
        "title": "Saffron & Salt",
        "genre": "Drama",
        "language": "English",
        "duration_mins": 118,
        "rating": "U",
        "imdb_score": "7.8",
        "release_year": 2026,
        "description": (
            "Two estranged sisters reunite to save their grandmother's century-old spice shop "
            "in Old Delhi before a weekend auction."
        ),
        "cast": ["Zoya Khan", "Tara Kapoor", "Raghavendra Iyer"],
        "is_trending": False,
        "smart_tags": ["family", "culinary", "heartfelt", "delhi"],
        "accent_color": "#eab308",
        "posterUrl": "/public/images/posters/saffron-and-salt.jpg",
        "image": "/public/images/posters/saffron-and-salt.jpg",
        "gradient": "linear-gradient(135deg, #29150c 0%, #5c2812 55%, #ca8a04 100%)",
    },
    {
        "movie_id": "mov-109",
        "title": "Orbital Drift",
        "genre": "Sci-Fi",
        "language": "English",
        "duration_mins": 148,
        "rating": "UA",
        "imdb_score": "8.5",
        "release_year": 2026,
        "description": (
            "After a solar flare knocks out communications on a lunar relay station, "
            "a flight medic has nine hours to guide a stranded crew home."
        ),
        "cast": ["Kabir Sen", "Neha Kulkarni", "Isaac Reyes"],
        "is_trending": False,
        "smart_tags": ["space", "survival", "imax-3d", "lunar"],
        "accent_color": "#38bdf8",
        "posterUrl": "/public/images/posters/orbital-drift.jpg",
        "image": "/public/images/posters/orbital-drift.jpg",
        "gradient": "linear-gradient(135deg, #020617 0%, #0f172a 55%, #1e3a8a 100%)",
    },
    {
        "movie_id": "mov-110",
        "title": "The Banyan Protocol",
        "genre": "Mystery",
        "language": "English",
        "duration_mins": 129,
        "rating": "UA",
        "imdb_score": "8.0",
        "release_year": 2026,
        "description": (
            "An archivist digitizing colonial land maps in Kochi discovers a cipher "
            "linking five vanished survey teams."
        ),
        "cast": ["Siddharth Menon", "Ananya Verma", "Kiran Hegde"],
        "is_trending": False,
        "smart_tags": ["cipher", "kochi", "investigative", "dolby-atmos"],
        "accent_color": "#2dd4bf",
        "posterUrl": "/public/images/posters/banyan-protocol.jpg",
        "image": "/public/images/posters/banyan-protocol.jpg",
        "gradient": "linear-gradient(135deg, #042f2e 0%, #0f172a 60%, #115e59 100%)",
    },
    {
        "movie_id": "mov-111",
        "title": "Paper Lanterns of Kodaikanal",
        "genre": "Romance",
        "language": "English",
        "duration_mins": 115,
        "rating": "U",
        "imdb_score": "7.6",
        "release_year": 2026,
        "description": (
            "Over one foggy winter festival in the hills, a botanist and a travel photographer "
            "keep swapping the same lost film camera."
        ),
        "cast": ["Aarav Krishnan", "Diya Thomas", "Rohan Bedi"],
        "is_trending": False,
        "smart_tags": ["feel-good", "hills", "festival", "date-night"],
        "accent_color": "#ec4899",
        "posterUrl": "/public/images/posters/paper-lanterns-kodaikanal.jpg",
        "image": "/public/images/posters/paper-lanterns-kodaikanal.jpg",
        "gradient": "linear-gradient(135deg, #1e1b4b 0%, #4c1d95 55%, #9d174d 100%)",
    },
    {
        "movie_id": "mov-112",
        "title": "Red Soil Rivals",
        "genre": "Sports",
        "language": "English",
        "duration_mins": 138,
        "rating": "U",
        "imdb_score": "8.4",
        "release_year": 2026,
        "description": (
            "An underdog kabaddi squad from a coastal Andhra village trains on salt flats "
            "to qualify for the national finals."
        ),
        "cast": ["Karthik Reddy", "Prakash Naidu", "Swathi Raju"],
        "is_trending": False,
        "smart_tags": ["kabaddi", "underdog", "inspiring", "dolby-atmos"],
        "accent_color": "#ea580c",
        "posterUrl": "/public/images/posters/red-soil-rivals.jpg",
        "image": "/public/images/posters/red-soil-rivals.jpg",
        "gradient": "linear-gradient(135deg, #1e293b 0%, #9a3412 55%, #d97706 100%)",
    },
    {
        "movie_id": "mov-113",
        "title": "Clockmaker of Jaipur",
        "genre": "Animation",
        "language": "English",
        "duration_mins": 104,
        "rating": "U",
        "imdb_score": "8.2",
        "release_year": 2026,
        "description": (
            "A curious apprentice accidentally winds a brass rooftop sundial that pauses "
            "sunlight across the pink city until dusk."
        ),
        "cast": ["Ishaan Sharma", "Kavya Joshi", "Boman Mirza"],
        "is_trending": False,
        "smart_tags": ["family", "magic", "jaipur", "3d"],
        "accent_color": "#fbbf24",
        "posterUrl": "/public/images/posters/clockmaker-of-jaipur.jpg",
        "image": "/public/images/posters/clockmaker-of-jaipur.jpg",
        "gradient": "linear-gradient(135deg, #312e81 0%, #be185d 55%, #fb923c 100%)",
    },
    {
        "movie_id": "mov-114",
        "title": "Echoes in the Backwaters",
        "genre": "Horror",
        "language": "English",
        "duration_mins": 121,
        "rating": "A",
        "imdb_score": "7.4",
        "release_year": 2026,
        "description": (
            "A sound recordist renting a restored houseboat in Alappuzha captures footsteps "
            "on deck every night at 2:14 AM."
        ),
        "cast": ["Nikhil Varghese", "Shreya Pillai", "Devika Menon"],
        "is_trending": False,
        "smart_tags": ["supernatural", "kerala", "sound-design", "dolby-atmos"],
        "accent_color": "#14b8a6",
        "posterUrl": "/public/images/posters/echoes-in-the-backwaters.jpg",
        "image": "/public/images/posters/echoes-in-the-backwaters.jpg",
        "gradient": "linear-gradient(135deg, #020617 0%, #0f292e 55%, #134e4a 100%)",
    },
    {
        "movie_id": "mov-115",
        "title": "Grandma's Startup",
        "genre": "Comedy",
        "language": "English",
        "duration_mins": 110,
        "rating": "U",
        "imdb_score": "7.9",
        "release_year": 2026,
        "description": (
            "Three retired neighbors in Bengaluru pitch a homemade pickle subscription app "
            "and accidentally spark a bidding war."
        ),
        "cast": ["Revathi Murthy", "Suresh Kamath", "Lakshmi Bhat"],
        "is_trending": False,
        "smart_tags": ["bengaluru", "laughs", "feel-good", "family"],
        "accent_color": "#10b981",
        "posterUrl": "/public/images/posters/grandmas-startup.jpg",
        "image": "/public/images/posters/grandmas-startup.jpg",
        "gradient": "linear-gradient(135deg, #065f46 0%, #0d9488 55%, #d97706 100%)",
    },
    {
        "movie_id": "mov-116",
        "title": "Saltwind Horizon",
        "genre": "Adventure",
        "language": "English",
        "duration_mins": 146,
        "rating": "UA",
        "imdb_score": "8.3",
        "release_year": 2026,
        "description": (
            "Following a weathered brass logbook, a young marine biologist sails across "
            "the Andaman islands in search of a glowing reef."
        ),
        "cast": ["Rhea D'Souza", "Varun Roy", "Neil Fernandes"],
        "is_trending": False,
        "smart_tags": ["ocean", "andaman", "4dx", "expedition"],
        "accent_color": "#0ea5e9",
        "posterUrl": "/public/images/posters/saltwind-horizon.jpg",
        "image": "/public/images/posters/saltwind-horizon.jpg",
        "gradient": "linear-gradient(135deg, #082f49 0%, #0284c7 55%, #0f766e 100%)",
    },
]

DEFAULT_POSTERS_BY_ID = {m["movie_id"]: m["posterUrl"] for m in SAMPLE_MOVIES}

SAMPLE_SHOWTIMES = [
    {
        "show_id": "show-101-1",
        "movie_id": "mov-101",
        "theater_name": "Movie Magic Grand IMAX",
        "city": "New York",
        "screen_name": "Screen 1 - IMAX Laser",
        "show_date": "Today",
        "show_time": "06:30 PM",
        "format": "IMAX 3D",
        "base_price": 550,
        "vip_price": 780,
        "total_seats": 60,
        "booked_seats": ["C4", "C5", "C6", "D5", "D6", "E4", "E5"],
    },
    {
        "show_id": "show-101-2",
        "movie_id": "mov-101",
        "theater_name": "Movie Magic Luxe Downtown",
        "city": "New York",
        "screen_name": "Screen 3 - Dolby Atmos",
        "show_date": "Today",
        "show_time": "09:15 PM",
        "format": "Dolby Atmos",
        "base_price": 380,
        "vip_price": 580,
        "total_seats": 60,
        "booked_seats": ["B3", "B4", "D4", "D7", "F5", "F6"],
    },
    {
        "show_id": "show-102-1",
        "movie_id": "mov-102",
        "theater_name": "Movie Magic Grand IMAX",
        "city": "New York",
        "screen_name": "Screen 2 - 4DX Motion",
        "show_date": "Today",
        "show_time": "07:00 PM",
        "format": "4DX",
        "base_price": 560,
        "vip_price": 790,
        "total_seats": 60,
        "booked_seats": ["C2", "C3", "D3", "D4", "D5", "D6", "D7", "E5", "E6"],
    },
    {
        "show_id": "show-102-2",
        "movie_id": "mov-102",
        "theater_name": "Movie Magic Midtown Cineplex",
        "city": "San Francisco",
        "screen_name": "Screen 5 - Digital",
        "show_date": "Tomorrow",
        "show_time": "08:45 PM",
        "format": "2D",
        "base_price": 280,
        "vip_price": 440,
        "total_seats": 60,
        "booked_seats": ["A1", "A2", "D5", "D6"],
    },
    {
        "show_id": "show-103-1",
        "movie_id": "mov-103",
        "theater_name": "Movie Magic Luxe Downtown",
        "city": "New York",
        "screen_name": "Screen 4 - Acoustic Suite",
        "show_date": "Today",
        "show_time": "05:45 PM",
        "format": "Dolby Atmos",
        "base_price": 350,
        "vip_price": 540,
        "total_seats": 60,
        "booked_seats": ["D5", "D6", "E4"],
    },
    {
        "show_id": "show-104-1",
        "movie_id": "mov-104",
        "theater_name": "Movie Magic Midtown Cineplex",
        "city": "Chicago",
        "screen_name": "Screen 2 - Prime",
        "show_date": "Today",
        "show_time": "10:00 PM",
        "format": "2D",
        "base_price": 290,
        "vip_price": 450,
        "total_seats": 60,
        "booked_seats": ["C5", "C6", "D4", "D5", "D6", "D7", "E5", "E6"],
    },
    {
        "show_id": "show-105-1",
        "movie_id": "mov-105",
        "theater_name": "Movie Magic Luxe Downtown",
        "city": "San Francisco",
        "screen_name": "Screen 6 - Boutique",
        "show_date": "Today",
        "show_time": "06:15 PM",
        "format": "2D",
        "base_price": 250,
        "vip_price": 400,
        "total_seats": 60,
        "booked_seats": ["E3", "E4", "F5", "F6"],
    },
    {
        "show_id": "show-106-1",
        "movie_id": "mov-106",
        "theater_name": "Movie Magic Grand IMAX",
        "city": "New York",
        "screen_name": "Screen 1 - IMAX Laser",
        "show_date": "Tomorrow",
        "show_time": "07:30 PM",
        "format": "IMAX 3D",
        "base_price": 520,
        "vip_price": 750,
        "total_seats": 60,
        "booked_seats": ["C4", "C5", "D4", "D5", "D6", "E5", "E6", "F4", "F5"],
    },
    {
        "show_id": "show-107-1",
        "movie_id": "mov-107",
        "theater_name": "Movie Magic Grand IMAX",
        "city": "Hyderabad",
        "screen_name": "Screen 2 - IMAX Laser",
        "show_date": "Today",
        "show_time": "06:45 PM",
        "format": "IMAX 2D",
        "base_price": 380,
        "vip_price": 560,
        "total_seats": 60,
        "booked_seats": ["C5", "C6", "D4", "D5", "E5"],
    },
    {
        "show_id": "show-108-1",
        "movie_id": "mov-108",
        "theater_name": "Movie Magic Heritage Screens",
        "city": "New Delhi",
        "screen_name": "Screen 4 - Classic",
        "show_date": "Today",
        "show_time": "05:30 PM",
        "format": "2D",
        "base_price": 240,
        "vip_price": 390,
        "total_seats": 60,
        "booked_seats": ["D5", "D6", "E4", "E5"],
    },
    {
        "show_id": "show-109-1",
        "movie_id": "mov-109",
        "theater_name": "Movie Magic Grand IMAX",
        "city": "Bengaluru",
        "screen_name": "Screen 1 - IMAX 3D",
        "show_date": "Today",
        "show_time": "08:15 PM",
        "format": "IMAX 3D",
        "base_price": 540,
        "vip_price": 780,
        "total_seats": 60,
        "booked_seats": ["C4", "C5", "D4", "D5", "D6", "E4", "E5"],
    },
    {
        "show_id": "show-110-1",
        "movie_id": "mov-110",
        "theater_name": "Movie Magic Luxe Downtown",
        "city": "Kochi",
        "screen_name": "Screen 3 - Dolby Atmos",
        "show_date": "Today",
        "show_time": "07:45 PM",
        "format": "Dolby Atmos",
        "base_price": 310,
        "vip_price": 480,
        "total_seats": 60,
        "booked_seats": ["B4", "C5", "D5", "D6"],
    },
    {
        "show_id": "show-111-1",
        "movie_id": "mov-111",
        "theater_name": "Movie Magic Midtown Cineplex",
        "city": "Chennai",
        "screen_name": "Screen 5 - Boutique",
        "show_date": "Today",
        "show_time": "06:00 PM",
        "format": "2D",
        "base_price": 220,
        "vip_price": 360,
        "total_seats": 60,
        "booked_seats": ["D5", "D6", "F4", "F5"],
    },
    {
        "show_id": "show-112-1",
        "movie_id": "mov-112",
        "theater_name": "Movie Magic Grand Arena",
        "city": "Visakhapatnam",
        "screen_name": "Screen 1 - Dolby Atmos",
        "show_date": "Today",
        "show_time": "07:15 PM",
        "format": "Dolby Atmos",
        "base_price": 290,
        "vip_price": 460,
        "total_seats": 60,
        "booked_seats": ["C4", "C5", "D4", "D5", "E5", "E6"],
    },
    {
        "show_id": "show-113-1",
        "movie_id": "mov-113",
        "theater_name": "Movie Magic Pink City Multiplex",
        "city": "Jaipur",
        "screen_name": "Screen 2 - RealD 3D",
        "show_date": "Tomorrow",
        "show_time": "04:30 PM",
        "format": "3D",
        "base_price": 350,
        "vip_price": 520,
        "total_seats": 60,
        "booked_seats": ["C5", "C6", "D5", "E4"],
    },
    {
        "show_id": "show-114-1",
        "movie_id": "mov-114",
        "theater_name": "Movie Magic Luxe Downtown",
        "city": "Kochi",
        "screen_name": "Screen 4 - Dolby Atmos",
        "show_date": "Today",
        "show_time": "10:15 PM",
        "format": "Dolby Atmos",
        "base_price": 280,
        "vip_price": 440,
        "total_seats": 60,
        "booked_seats": ["D4", "D5", "E5", "E6"],
    },
    {
        "show_id": "show-115-1",
        "movie_id": "mov-115",
        "theater_name": "Movie Magic Midtown Cineplex",
        "city": "Bengaluru",
        "screen_name": "Screen 6 - Prime",
        "show_date": "Today",
        "show_time": "06:20 PM",
        "format": "2D",
        "base_price": 230,
        "vip_price": 370,
        "total_seats": 60,
        "booked_seats": ["C4", "D5", "D6"],
    },
    {
        "show_id": "show-116-1",
        "movie_id": "mov-116",
        "theater_name": "Movie Magic Grand IMAX",
        "city": "Mumbai",
        "screen_name": "Screen 2 - 4DX Motion",
        "show_date": "Tomorrow",
        "show_time": "08:00 PM",
        "format": "4DX",
        "base_price": 490,
        "vip_price": 720,
        "total_seats": 60,
        "booked_seats": ["C3", "C4", "D4", "D5", "E5", "E6"],
    },
]


# ---------------------------------------------------------------------------
# Utility Helpers
# ---------------------------------------------------------------------------
def to_native(value):
    """Recursively convert DynamoDB Decimal values to Python int or float."""
    if isinstance(value, list):
        return [to_native(v) for v in value]
    if isinstance(value, dict):
        return {k: to_native(v) for k, v in value.items()}
    if isinstance(value, Decimal):
        return int(value) if value % 1 == 0 else float(value)
    return value


def to_dynamodb(value):
    """Recursively convert Python floats to Decimal for DynamoDB compatibility."""
    if isinstance(value, list):
        return [to_dynamodb(v) for v in value]
    if isinstance(value, dict):
        return {k: to_dynamodb(v) for k, v in value.items()}
    if isinstance(value, float):
        return Decimal(str(round(value, 2)))
    return value


def now_iso():
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def compute_crowd_status(show):
    """Return human-readable occupancy metrics for a showtime."""
    total = int(show.get("total_seats", 60)) or 60
    booked = len(show.get("booked_seats", []))
    pct = round((booked / total) * 100)
    if pct >= 75:
        label = "Almost Full"
        tone = "danger"
    elif pct >= 40:
        label = "Filling Fast"
        tone = "warning"
    else:
        label = "Seats Available"
        tone = "success"
    return {
        "booked_count": booked,
        "available_count": max(0, total - booked),
        "occupancy_pct": pct,
        "status_label": label,
        "status_tone": tone,
    }


def compute_smart_seats(booked_seats, count=2, prefer_vip=False):
    """
    Smart seat recommendation engine:
    Finds contiguous seats closest to the sweet-spot center (rows D/C or VIP E/F, cols 5-6).
    """
    count = max(1, min(int(count), 6))
    booked_set = set(booked_seats or [])
    row_priority = ["E", "F", "D", "C", "B", "A"] if prefer_vip else ["D", "C", "E", "B", "F", "A"]

    best_group = None
    best_score = float("inf")

    for row_idx, row in enumerate(row_priority):
        for start_col in range(1, 11 - count + 1):
            candidate = [f"{row}{c}" for c in range(start_col, start_col + count)]
            if any(seat in booked_set for seat in candidate):
                continue
            center_col = start_col + (count - 1) / 2.0
            center_dist = abs(center_col - 5.5)
            score = row_idx * 3.0 + center_dist
            if score < best_score:
                best_score = score
                best_group = candidate

    if best_group:
        return best_group

    # Fallback: pick any available individual seats
    available = [
        f"{r}{c}"
        for r in row_priority
        for c in COLS
        if f"{r}{c}" not in booked_set
    ]
    return available[:count]


# ---------------------------------------------------------------------------
# Data Layer: AWS DynamoDB + SNS with Safe Local Demo Fallback
# ---------------------------------------------------------------------------
class MovieMagicStore:
    """Unified persistence and notification layer backed by AWS Boto3 or local demo mode."""

    def __init__(self):
        self.mode = "local"
        self.init_reason = "Initialized in local demo mode."
        self.dynamodb = None
        self.sns = None
        self.tables = {}
        self.local_db = {
            "users": {},
            "movies": {m["movie_id"]: dict(m) for m in SAMPLE_MOVIES},
            "showtimes": {s["show_id"]: dict(s) for s in SAMPLE_SHOWTIMES},
            "bookings": {},
        }
        self._connect()

    def _connect(self):
        if MOVIE_MAGIC_MODE == "local":
            self.mode = "local"
            self.init_reason = "MOVIE_MAGIC_MODE=local is configured."
            return

        if boto3 is None:
            if MOVIE_MAGIC_MODE == "aws":
                self.mode = "aws_error"
                self.init_reason = "boto3 is not installed. Run: pip install boto3"
            else:
                self.mode = "local"
                self.init_reason = "boto3 package not installed; running in Local Demo Mode."
            return

        try:
            session_aws = boto3.session.Session(region_name=AWS_REGION)
            creds = session_aws.get_credentials()
            if creds is None:
                raise NoCredentialsError()

            self.dynamodb = session_aws.resource("dynamodb")
            self.sns = session_aws.client("sns")

            table_map = {
                "users": USERS_TABLE_NAME,
                "movies": MOVIES_TABLE_NAME,
                "showtimes": SHOWTIMES_TABLE_NAME,
                "bookings": BOOKINGS_TABLE_NAME,
            }

            # Verify DynamoDB table connectivity
            for key, tbl_name in table_map.items():
                tbl = self.dynamodb.Table(tbl_name)
                tbl.load()
                self.tables[key] = tbl

            self.mode = "aws"
            self.init_reason = f"Connected to AWS DynamoDB in {AWS_REGION}."
            self.ensure_seed_data()

        except (NoCredentialsError, ClientError, BotoCoreError) as exc:
            if MOVIE_MAGIC_MODE == "aws":
                # Keep aws mode flagged with error so /aws-status displays diagnostic info
                self.mode = "aws_error"
                self.init_reason = f"AWS connection failed: {exc}"
            else:
                self.mode = "local"
                self.init_reason = (
                    f"AWS credentials or DynamoDB tables unavailable ({type(exc).__name__}); "
                    "running in Local Demo Mode."
                )

    def get_aws_health(self):
        """Return live status of AWS DynamoDB tables, SNS, and runtime mode."""
        table_statuses = {}
        for key, tbl_name in [
            ("users", USERS_TABLE_NAME),
            ("movies", MOVIES_TABLE_NAME),
            ("showtimes", SHOWTIMES_TABLE_NAME),
            ("bookings", BOOKINGS_TABLE_NAME),
        ]:
            if self.mode == "aws" and key in self.tables:
                try:
                    self.tables[key].reload()
                    table_statuses[tbl_name] = {
                        "status": self.tables[key].table_status,
                        "item_count": self.tables[key].item_count,
                    }
                except ClientError as exc:
                    table_statuses[tbl_name] = {"status": "ERROR", "error": str(exc)}
            else:
                local_key = key
                table_statuses[tbl_name] = {
                    "status": "LOCAL_DEMO" if self.mode == "local" else "UNAVAILABLE",
                    "item_count": len(self.local_db.get(local_key, {})),
                }

        sns_status = "Configured" if (self.mode == "aws" and SNS_TOPIC_ARN) else "Not Configured (Simulated)"
        return {
            "mode": self.mode,
            "region": AWS_REGION,
            "message": self.init_reason,
            "tables": table_statuses,
            "sns_topic_arn": SNS_TOPIC_ARN or "Not set",
            "sns_status": sns_status,
        }

    def ensure_seed_data(self):
        """Seed sample movies and showtimes into DynamoDB if tables are empty."""
        if self.mode != "aws":
            return {"seeded": False, "reason": "Running in local mode"}

        seeded_items = 0
        movies_resp = self.tables["movies"].scan(Limit=1)
        if not movies_resp.get("Items"):
            for movie in SAMPLE_MOVIES:
                self.tables["movies"].put_item(Item=to_dynamodb(movie))
                seeded_items += 1

        shows_resp = self.tables["showtimes"].scan(Limit=1)
        if not shows_resp.get("Items"):
            for show in SAMPLE_SHOWTIMES:
                self.tables["showtimes"].put_item(Item=to_dynamodb(show))
                seeded_items += 1

        return {"seeded": seeded_items > 0, "count": seeded_items}

    # --- Users ---
    def get_user(self, email):
        email = email.strip().lower()
        if self.mode == "aws":
            resp = self.tables["users"].get_item(Key={"email": email})
            item = resp.get("Item")
            return to_native(item) if item else None
        return self.local_db["users"].get(email)

    def create_user(self, full_name, email, phone, password, preferred_genre="Sci-Fi"):
        email = email.strip().lower()
        user_item = {
            "email": email,
            "user_id": f"usr-{uuid.uuid4().hex[:10]}",
            "full_name": full_name.strip(),
            "phone": phone.strip(),
            "password_hash": generate_password_hash(password),
            "preferred_genre": preferred_genre.strip() or "Sci-Fi",
            "created_at": now_iso(),
        }
        if self.mode == "aws":
            self.tables["users"].put_item(
                Item=to_dynamodb(user_item),
                ConditionExpression="attribute_not_exists(email)",
            )
        else:
            if email in self.local_db["users"]:
                raise ValueError("An account with this email already exists.")
            self.local_db["users"][email] = user_item
        return user_item

    # --- Movies ---
    def _enrich_movie(self, movie):
        if not movie:
            return None
        copy_m = dict(movie)
        fallback_poster = DEFAULT_POSTERS_BY_ID.get(copy_m.get("movie_id"), "")
        poster = copy_m.get("posterUrl") or copy_m.get("image") or copy_m.get("poster_url") or fallback_poster
        copy_m["posterUrl"] = poster
        copy_m["image"] = poster
        return copy_m

    def list_movies(self):
        if self.mode == "aws":
            resp = self.tables["movies"].scan()
            items = [self._enrich_movie(to_native(item)) for item in resp.get("Items", [])]
        else:
            items = [self._enrich_movie(m) for m in self.local_db["movies"].values()]
        return sorted(items, key=lambda m: m.get("movie_id", ""))

    def get_movie(self, movie_id):
        if self.mode == "aws":
            resp = self.tables["movies"].get_item(Key={"movie_id": movie_id})
            item = resp.get("Item")
            return self._enrich_movie(to_native(item)) if item else None
        return self._enrich_movie(self.local_db["movies"].get(movie_id))

    # --- Showtimes ---
    def list_showtimes(self, movie_id=None):
        if self.mode == "aws":
            if movie_id:
                resp = self.tables["showtimes"].scan(
                    FilterExpression=boto3.dynamodb.conditions.Attr("movie_id").eq(movie_id)
                )
            else:
                resp = self.tables["showtimes"].scan()
            items = [to_native(item) for item in resp.get("Items", [])]
        else:
            items = list(self.local_db["showtimes"].values())
            if movie_id:
                items = [s for s in items if s.get("movie_id") == movie_id]

        enriched = []
        for s in sorted(items, key=lambda x: x.get("show_id", "")):
            copy_s = dict(s)
            copy_s["crowd"] = compute_crowd_status(copy_s)
            enriched.append(copy_s)
        return enriched

    def get_showtime(self, show_id):
        if self.mode == "aws":
            resp = self.tables["showtimes"].get_item(Key={"show_id": show_id})
            item = resp.get("Item")
            item = to_native(item) if item else None
        else:
            item = self.local_db["showtimes"].get(show_id)
        if item:
            copy_s = dict(item)
            copy_s["crowd"] = compute_crowd_status(copy_s)
            return copy_s
        return None

    # --- Bookings ---
    def create_booking(self, user_email, customer_name, show_id, seats, payment_method="Card"):
        show = self.get_showtime(show_id)
        if not show:
            raise ValueError("Selected showtime was not found.")

        movie = self.get_movie(show["movie_id"])
        if not movie:
            raise ValueError("Associated movie was not found.")

        clean_seats = sorted(set(s.strip().upper() for s in seats if s.strip()))
        if not clean_seats or len(clean_seats) > 6:
            raise ValueError("Please select between 1 and 6 seats.")

        valid_seat_ids = {f"{r}{c}" for r in ROWS for c in COLS}
        for seat in clean_seats:
            if seat not in valid_seat_ids:
                raise ValueError(f"Invalid seat identifier: {seat}")

        current_booked = show.get("booked_seats", [])
        conflicts = [s for s in clean_seats if s in current_booked]
        if conflicts:
            raise ValueError(f"Seat(s) already booked: {', '.join(conflicts)}")

        base_price = float(show.get("base_price", 300))
        vip_price = float(show.get("vip_price", 500))
        ticket_subtotal = sum(vip_price if s[0] in VIP_ROWS else base_price for s in clean_seats)
        convenience_fee = round(CONVENIENCE_FEE_PER_TICKET * len(clean_seats), 2)
        total_amount = round(ticket_subtotal + convenience_fee, 2)

        booking_id = f"MM-{datetime.now(timezone.utc).strftime('%y%m%d')}-{uuid.uuid4().hex[:6].upper()}"

        if self.mode == "aws":
            expected_len = len(current_booked)
            cond_expr = (
                "attribute_not_exists(booked_seats) OR size(booked_seats) = :expected_len"
                if expected_len == 0
                else "size(booked_seats) = :expected_len"
            )
            try:
                self.tables["showtimes"].update_item(
                    Key={"show_id": show_id},
                    UpdateExpression="SET booked_seats = list_append(if_not_exists(booked_seats, :empty), :new_seats)",
                    ConditionExpression=cond_expr,
                    ExpressionAttributeValues={
                        ":empty": [],
                        ":new_seats": clean_seats,
                        ":expected_len": expected_len,
                    },
                )
            except ClientError as exc:
                if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
                    raise ValueError("One or more seats were just booked by someone else. Please re-select.")
                raise
        else:
            raw_show = self.local_db["showtimes"][show_id]
            raw_show["booked_seats"] = list(raw_show.get("booked_seats", [])) + clean_seats

        sns_status = self.send_sns_notification(
            subject=f"Movie Magic Ticket Confirmed: {movie['title']} ({booking_id})",
            message=(
                f"Hello {customer_name},\n\n"
                f"Your Movie Magic booking is CONFIRMED!\n"
                f"Booking ID: {booking_id}\n"
                f"Movie: {movie['title']} ({show['format']})\n"
                f"Theater: {show['theater_name']} - {show['screen_name']}\n"
                f"Showtime: {show['show_date']} at {show['show_time']}\n"
                f"Seats: {', '.join(clean_seats)}\n"
                f"Total Paid: ₹{total_amount:,.0f} ({payment_method})\n\n"
                f"Enjoy the show with Movie Magic!"
            ),
        )

        booking_item = {
            "booking_id": booking_id,
            "user_email": user_email.strip().lower(),
            "customer_name": customer_name,
            "movie_id": movie["movie_id"],
            "movie_title": movie["title"],
            "show_id": show_id,
            "theater_name": show["theater_name"],
            "screen_name": show["screen_name"],
            "show_date": show["show_date"],
            "show_time": show["show_time"],
            "format": show["format"],
            "seats": clean_seats,
            "seat_count": len(clean_seats),
            "ticket_subtotal": round(ticket_subtotal, 2),
            "convenience_fee": convenience_fee,
            "total_amount": total_amount,
            "payment_method": payment_method,
            "booking_status": "CONFIRMED",
            "sns_notification_status": sns_status,
            "booked_at": now_iso(),
        }

        if self.mode == "aws":
            self.tables["bookings"].put_item(Item=to_dynamodb(booking_item))
        else:
            self.local_db["bookings"][booking_id] = booking_item

        return booking_item

    def list_bookings(self, user_email=None):
        if self.mode == "aws":
            if user_email:
                resp = self.tables["bookings"].scan(
                    FilterExpression=boto3.dynamodb.conditions.Attr("user_email").eq(user_email.lower())
                )
            else:
                resp = self.tables["bookings"].scan()
            items = [to_native(i) for i in resp.get("Items", [])]
        else:
            items = list(self.local_db["bookings"].values())
            if user_email:
                items = [b for b in items if b.get("user_email") == user_email.lower()]

        return sorted(items, key=lambda b: b.get("booked_at", ""), reverse=True)

    def get_booking(self, booking_id):
        if self.mode == "aws":
            resp = self.tables["bookings"].get_item(Key={"booking_id": booking_id})
            item = resp.get("Item")
            return to_native(item) if item else None
        return self.local_db["bookings"].get(booking_id)

    def cancel_booking(self, booking_id, user_email=None):
        booking = self.get_booking(booking_id)
        if not booking:
            raise ValueError("Booking not found.")
        if user_email and booking.get("user_email") != user_email.lower():
            raise ValueError("You can only cancel your own bookings.")
        if booking.get("booking_status") == "CANCELLED":
            raise ValueError("This booking is already cancelled.")

        seats_to_release = set(booking.get("seats", []))
        show_id = booking.get("show_id")

        if self.mode == "aws":
            show = self.get_showtime(show_id)
            if show:
                updated_seats = [s for s in show.get("booked_seats", []) if s not in seats_to_release]
                self.tables["showtimes"].update_item(
                    Key={"show_id": show_id},
                    UpdateExpression="SET booked_seats = :seats",
                    ExpressionAttributeValues={":seats": updated_seats},
                )
            self.tables["bookings"].update_item(
                Key={"booking_id": booking_id},
                UpdateExpression="SET booking_status = :st",
                ExpressionAttributeValues={":st": "CANCELLED"},
            )
        else:
            raw_show = self.local_db["showtimes"].get(show_id)
            if raw_show:
                raw_show["booked_seats"] = [
                    s for s in raw_show.get("booked_seats", []) if s not in seats_to_release
                ]
            self.local_db["bookings"][booking_id]["booking_status"] = "CANCELLED"

        sns_status = self.send_sns_notification(
            subject=f"Movie Magic Booking Cancelled: {booking['movie_title']} ({booking_id})",
            message=(
                f"Your Movie Magic booking {booking_id} for {booking['movie_title']} "
                f"({booking['show_date']} at {booking['show_time']}) has been cancelled.\n"
                f"Released seats: {', '.join(booking.get('seats', []))}."
            ),
        )
        booking["booking_status"] = "CANCELLED"
        booking["sns_notification_status"] = sns_status
        return booking

    # --- Amazon SNS Notification ---
    def send_sns_notification(self, subject, message):
        """Publish booking/cancellation alerts via Amazon SNS when configured."""
        if self.mode == "aws" and self.sns and SNS_TOPIC_ARN:
            try:
                resp = self.sns.publish(
                    TopicArn=SNS_TOPIC_ARN,
                    Subject=subject[:100],
                    Message=message,
                )
                return f"AWS SNS Sent (MessageId: {resp.get('MessageId', 'ok')[:12]}...)"
            except (ClientError, BotoCoreError) as exc:
                return f"AWS SNS Error: {exc}"
        return "Simulated SNS Alert (Set SNS_TOPIC_ARN in AWS mode for live email/SMS)"


store = MovieMagicStore()


# ---------------------------------------------------------------------------
# Web Page Routes (Serving HTML Templates Only - No separate static folder)
# ---------------------------------------------------------------------------
@app.route("/public/images/<path:filename>")
def serve_poster_image(filename):
    """Serve bundled movie poster artwork without using a static/ folder."""
    return send_from_directory(os.path.join(app.root_path, "public", "images"), filename)


@app.route("/")
def index():
    user = session.get("user")
    movies = store.list_movies()
    showtimes = store.list_showtimes()

    # Map showtime count & earliest showtime to each movie
    shows_by_movie = {}
    for s in showtimes:
        shows_by_movie.setdefault(s["movie_id"], []).append(s)

    for m in movies:
        m_shows = shows_by_movie.get(m["movie_id"], [])
        m["show_count"] = len(m_shows)
        m["formats"] = sorted({s["format"] for s in m_shows})
        m["min_price"] = min((s["base_price"] for s in m_shows), default=250)
        m["showtimes"] = [
            {
                "show_id": s["show_id"],
                "theater_name": s.get("theater_name", ""),
                "city": s.get("city", ""),
                "show_date": s.get("show_date", "Today"),
                "show_time": s.get("show_time", ""),
                "format": s.get("format", ""),
                "base_price": s.get("base_price", 250),
            }
            for s in m_shows
        ]

    preferred_genre = user.get("preferred_genre") if user else None
    smart_picks = [
        m for m in movies if (preferred_genre and m["genre"].lower() == preferred_genre.lower()) or m.get("is_trending")
    ][:4]

    genres = sorted({m["genre"] for m in movies})
    formats = sorted({s["format"] for s in showtimes})
    cities = sorted({s["city"] for s in showtimes})

    return render_template(
        "index.html",
        user=user,
        movies=movies,
        smart_picks=smart_picks,
        genres=genres,
        formats=formats,
        cities=cities,
        aws_mode=store.mode,
    )


@app.route("/movie/<movie_id>")
def movie_detail(movie_id):
    movie = store.get_movie(movie_id)
    if not movie:
        return redirect(url_for("index"))

    showtimes = store.list_showtimes(movie_id=movie_id)
    return render_template(
        "movie_detail.html",
        user=session.get("user"),
        movie=movie,
        showtimes=showtimes,
        rows=ROWS,
        cols=COLS,
        vip_rows=list(VIP_ROWS),
        convenience_fee=CONVENIENCE_FEE_PER_TICKET,
        aws_mode=store.mode,
    )


@app.route("/bookings")
def bookings_page():
    user = session.get("user")
    bookings = store.list_bookings(user_email=user["email"]) if user else store.list_bookings()
    return render_template(
        "bookings.html",
        user=user,
        bookings=bookings,
        aws_mode=store.mode,
    )


@app.route("/auth")
def auth_page():
    if session.get("user"):
        return redirect(url_for("index"))
    return render_template("auth.html", user=None, aws_mode=store.mode)


@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("index"))


@app.route("/aws-status")
def aws_status_page():
    return render_template(
        "aws_status.html",
        user=session.get("user"),
        health=store.get_aws_health(),
        aws_mode=store.mode,
    )


# ---------------------------------------------------------------------------
# JSON API Endpoints
# ---------------------------------------------------------------------------
@app.route("/health")
def health():
    """EC2 / Load Balancer health check endpoint."""
    return jsonify({"status": "healthy", "service": "Movie Magic", **store.get_aws_health()}), 200


@app.route("/api/register", methods=["POST"])
def api_register():
    data = request.get_json(silent=True) or {}
    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    phone = (data.get("phone") or "").strip()
    password = data.get("password") or ""
    preferred_genre = (data.get("preferred_genre") or "Sci-Fi").strip()

    if not full_name or not email or len(password) < 6:
        return jsonify({"error": "Full name, valid email, and password (6+ chars) are required."}), 400

    try:
        user_item = store.create_user(full_name, email, phone, password, preferred_genre)
    except ClientError as exc:
        if exc.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return jsonify({"error": "An account with this email already exists."}), 409
        return jsonify({"error": str(exc)}), 500
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 409

    session["user"] = {
        "email": user_item["email"],
        "full_name": user_item["full_name"],
        "phone": user_item["phone"],
        "preferred_genre": user_item["preferred_genre"],
    }
    return jsonify({"message": "Account created successfully!", "user": session["user"]}), 201


@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    user_item = store.get_user(email)
    if not user_item or not check_password_hash(user_item["password_hash"], password):
        return jsonify({"error": "Invalid email or password."}), 401

    session["user"] = {
        "email": user_item["email"],
        "full_name": user_item["full_name"],
        "phone": user_item.get("phone", ""),
        "preferred_genre": user_item.get("preferred_genre", "Sci-Fi"),
    }
    return jsonify({"message": "Logged in successfully!", "user": session["user"]}), 200


@app.route("/api/showtimes/<show_id>/smart-seats")
def api_smart_seats(show_id):
    show = store.get_showtime(show_id)
    if not show:
        return jsonify({"error": "Showtime not found"}), 404

    count = request.args.get("count", default=2, type=int)
    prefer_vip = request.args.get("vip", default="false").lower() == "true"
    recommended = compute_smart_seats(show.get("booked_seats", []), count=count, prefer_vip=prefer_vip)
    return jsonify({"show_id": show_id, "recommended_seats": recommended, "count": len(recommended)})


@app.route("/api/book", methods=["POST"])
def api_book():
    data = request.get_json(silent=True) or {}
    user = session.get("user")

    show_id = (data.get("show_id") or "").strip()
    seats = data.get("seats") or []
    payment_method = (data.get("payment_method") or "Credit / Debit Card").strip()
    guest_email = (data.get("email") or "").strip().lower()
    guest_name = (data.get("customer_name") or "").strip()

    user_email = user["email"] if user else (guest_email or "guest@moviemagic.local")
    customer_name = user["full_name"] if user else (guest_name or "Movie Magic Guest")

    try:
        booking = store.create_booking(
            user_email=user_email,
            customer_name=customer_name,
            show_id=show_id,
            seats=seats,
            payment_method=payment_method,
        )
        return jsonify({"message": "Booking confirmed!", "booking": booking}), 201
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"Booking failed: {exc}"}), 500


@app.route("/api/bookings/<booking_id>/cancel", methods=["POST"])
def api_cancel_booking(booking_id):
    user = session.get("user")
    user_email = user["email"] if user else None
    try:
        booking = store.cancel_booking(booking_id, user_email=user_email)
        return jsonify({"message": "Booking cancelled and seats released.", "booking": booking}), 200
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"error": f"Cancellation failed: {exc}"}), 500


@app.route("/api/aws/seed", methods=["POST"])
def api_seed_aws():
    """Manually trigger seeding of sample movies and showtimes into DynamoDB."""
    try:
        result = store.ensure_seed_data()
        return jsonify({"status": "ok", **result}), 200
    except Exception as exc:
        return jsonify({"status": "error", "error": str(exc)}), 500


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    debug_mode = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    print(f"[Movie Magic] Mode: {store.mode.upper()} | {store.init_reason}")
    app.run(host="0.0.0.0", port=port, debug=debug_mode)
