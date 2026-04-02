import os

class Config:
    SQLALCHEMY_DATABASE_URI = "postgresql://postgres:root123@localhost/eventdb"
    SQLALCHEMY_TRACK_MODIFICATIONS = False