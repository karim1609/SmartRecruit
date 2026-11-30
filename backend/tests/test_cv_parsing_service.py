"""
Unit tests for CVParsingService.

Tests section segmentation, contact detail extraction, skills taxonomy matching,
work experience and education extraction, and edge cases.
"""

import pytest

from app.services.cv_parsing_service import CVParsingService, cv_parsing_service


@pytest.fixture
def parser():
    return CVParsingService()


SAMPLE_ENGLISH_CV = """
John Doe
Senior Software Engineer
Email: john.doe@example.com
Phone: +212 600-112233
Location: Casablanca, Morocco

Professional Summary
Passionate Full-Stack Developer with 5 years of experience designing scalable web applications and microservices.

Skills
Python, FastAPI, Django, React, TypeScript, Docker, Kubernetes, MongoDB, PostgreSQL, Redis, Git, CI/CD, Agile

Work Experience
Senior Backend Engineer - TechCorp
2021 - Present
- Architected RESTful microservices with FastAPI and MongoDB.
- Optimized database queries and caching with Redis.

Software Engineer - InnovateLab
2019 - 2021
- Developed responsive web interfaces using React and TypeScript.
- Maintained Docker containers and CI/CD pipelines.

Education
Master in Computer Science - University of Science
2017 - 2019

Bachelor in Software Engineering - National School of Applied Sciences
2014 - 2017

Languages
English, French, Arabic

Certifications
AWS Certified Solutions Architect
"""

SAMPLE_FRENCH_CV = """
Karim Alami
Développeur Full Stack
karim.alami@gmail.com
0612345678
Rabat

Profil
Ingénieur logiciel avec 4 ans d'expérience dans le développement d'applications cloud et web.

Compétences
Python, Django, FastAPI, React.js, Tailwind, PostgreSQL, Docker, Git, Travail d'équipe, Autonomie

Expériences professionnelles
Lead Développeur Python - Digital Solutions
2022 - 2024
- Développement d'APIs REST sous FastAPI et Django.

Développeur Python - WebAgency
2020 - 2022
- Création d'applications web et intégration frontend React.

Formation
Diplôme d'Ingénieur d'État - ENSIAS
2015 - 2020

Langues
Français, Anglais, Arabe
"""


def test_parse_normal_english_cv(parser):
    """Test parsing a comprehensive English CV."""
    result = parser.parse(SAMPLE_ENGLISH_CV, filename="john_doe.pdf")

    assert result["personal_info"]["full_name"] == "John Doe"
    assert result["personal_info"]["email"] == "john.doe@example.com"
    assert "212" in result["personal_info"]["phone"]
    assert result["personal_info"]["location"] == "Casablanca"

    assert result["summary"] is not None
    assert "Full-Stack Developer" in result["summary"]

    skills = result["skills"]
    assert "python" in skills
    assert "fastapi" in skills
    assert "docker" in skills
    assert "mongodb" in skills

    assert len(result["experience"]) >= 2
    assert len(result["education"]) >= 2
    assert "English" in result["languages"]
    assert "French" in result["languages"]
    assert result["years_of_experience"] >= 4.0


def test_parse_french_cv(parser):
    """Test parsing a French CV with French headings."""
    result = parser.parse(SAMPLE_FRENCH_CV, filename="karim_cv.pdf")

    assert result["personal_info"]["email"] == "karim.alami@gmail.com"
    assert result["personal_info"]["location"] == "Rabat"

    skills = result["skills"]
    assert "python" in skills
    assert "fastapi" in skills
    assert "react.js" in skills or "react" in skills
    assert "docker" in skills

    assert len(result["experience"]) >= 2
    assert len(result["education"]) >= 1
    assert "Français" in result["languages"] or "French" in result["languages"]


def test_parse_empty_and_blank_text(parser):
    """Test parser behavior on empty string or whitespace."""
    result_empty = parser.parse("")
    assert result_empty["personal_info"]["email"] is None
    assert result_empty["skills"] == []
    assert result_empty["experience"] == []
    assert result_empty["years_of_experience"] == 0.0

    result_whitespace = parser.parse("   \n\n\t  ")
    assert result_whitespace["personal_info"]["email"] is None
    assert result_whitespace["skills"] == []


def test_parse_missing_fields_never_hallucinates(parser):
    """Test that absent fields remain None or empty list, never invented."""
    minimal_cv = "Jane Smith\nPython Developer\njane@test.com"
    result = parser.parse(minimal_cv)

    assert result["personal_info"]["email"] == "jane@test.com"
    assert result["personal_info"]["phone"] is None
    assert result["personal_info"]["location"] is None
    assert result["summary"] is None
    assert result["education"] == []
    assert result["certifications"] == []
    assert "python" in result["skills"]


def test_special_syntax_skills(parser):
    """Test exact detection of tricky tech names like C++, C#, .NET."""
    text = "Proficient in C++, C#, .NET, and System Design with 3 years of experience."
    result = parser.parse(text)

    skills = result["skills"]
    assert "c++" in skills
    assert "c#" in skills
    assert ".net" in skills
    assert "system design" in skills
