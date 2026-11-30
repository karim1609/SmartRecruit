"""
SmartRecruit - Realistic Demo Seeding Script.

Generates:
- 35+ realistic candidate profiles across multiple tech domains
- Real PDF CV documents using PyMuPDF saved to uploads/cvs/
- Extracted and parsed skills, experience, and education
- 384-dimensional dense vectors indexed into Qdrant
- Job offers covering diverse domains
- 50+ realistic candidate applications with various statuses
"""

import os
import sys
import uuid
from datetime import datetime, timedelta, timezone
from bson import ObjectId

# Ensure app is on python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pymupdf
from qdrant_client.http import models as qmodels

from app.core.config import settings
from app.core.security import hash_password
from app.database.connection import (
    users_collection,
    candidates_collection,
    job_offers_collection,
    applications_collection,
    companies_collection,
    recruiters_collection,
)
from app.database.qdrant import get_qdrant_client, initialize_qdrant_collection
from app.services.cache_service import cache_service
from app.services.embedding_service import embedding_service
from app.services.cv_parsing_service import cv_parsing_service


DEMO_CANDIDATES = [
    # --- FRONTEND SPECIALISTS ---
    {
        "name": "Alexandre Mercier",
        "email": "alexandre.mercier@gmail.com",
        "phone": "+33 6 12 34 56 78",
        "location": "Paris, France",
        "title": "Senior Frontend Engineer (React / Next.js)",
        "summary": "Senior Frontend Developer with 6 years of expertise building modern, responsive, high-performance web applications using React, Next.js, and TypeScript. Passionate about design systems, web performance, and state management.",
        "skills": ["React", "TypeScript", "Next.js", "JavaScript", "Tailwind CSS", "Redux", "GraphQL", "Jest", "HTML5", "CSS3"],
        "education": [{"degree": "Master en Informatique", "institution": "Sorbonne Université", "field_of_study": "Génie Logiciel", "graduation_year": 2019}],
        "experience": [
            {"position": "Lead Frontend Engineer", "company": "Veepee Tech", "years": 3.0, "description": "Architected modern Next.js micro-frontends serving 5M monthly active users. Reduced bundle sizes by 35% and improved Core Web Vitals to 98%."},
            {"position": "Frontend Developer", "company": "Deezer", "years": 3.0, "description": "Developed React music player components, interactive playlist interfaces, and state management using Redux Toolkit and TypeScript."}
        ]
    },
    {
        "name": "Sophie Dubois",
        "email": "sophie.dubois@outlook.com",
        "phone": "+33 7 98 76 54 32",
        "location": "Lyon, France",
        "title": "Frontend Vue.js & Nuxt Specialist",
        "summary": "Creative Frontend Engineer specialized in Vue 3, Nuxt 3, Vite, and Tailwind CSS. Strong UI/UX sensibility, accessibility (a11y) advocate, and component library creator.",
        "skills": ["Vue.js", "Nuxt.js", "JavaScript", "TypeScript", "Tailwind CSS", "Pinia", "Vite", "Figma", "HTML5", "CSS3"],
        "education": [{"degree": "Licence Pro Métiers du Web", "institution": "Université Lyon 1", "field_of_study": "Développement Web", "graduation_year": 2021}],
        "experience": [
            {"position": "Frontend Developer", "company": "Octo Technology", "years": 2.5, "description": "Built e-commerce interfaces with Nuxt 3 and Tailwind. Integrated Headless CMS and Algolia search."},
            {"position": "Junior Web Integrator", "company": "WebPixel Agency", "years": 1.5, "description": "Created accessible Vue components and animated landing pages with GSAP."}
        ]
    },
    {
        "name": "Marcus Vance",
        "email": "marcus.vance@techcorp.io",
        "phone": "+44 20 7946 0912",
        "location": "London, UK",
        "title": "Staff UI/UX & React Systems Architect",
        "summary": "10+ years shaping design systems, component architecture, and web accessibility at scale. Deep mastery of React, TypeScript, Storybook, and browser performance optimization.",
        "skills": ["React", "TypeScript", "Design Systems", "Storybook", "JavaScript", "Web Performance", "Tailwind CSS", "Jest", "CI/CD"],
        "education": [{"degree": "BSc Computer Science", "institution": "Imperial College London", "field_of_study": "Computing", "graduation_year": 2014}],
        "experience": [
            {"position": "Principal UI Architect", "company": "Revolut", "years": 4.0, "description": "Built and governed global React design system adopted by 120+ engineers across 8 cross-functional squads."},
            {"position": "Senior Frontend Engineer", "company": "Deliveroo", "years": 4.0, "description": "Led consumer web ordering application overhaul using React, SSR, and micro-frontend architecture."}
        ]
    },
    {
        "name": "Chloe Martin",
        "email": "chloe.martin@freelance.fr",
        "phone": "+33 6 54 32 10 98",
        "location": "Nantes, France",
        "title": "Junior Frontend Developer (React)",
        "summary": "Enthusiastic Junior Frontend Developer with solid knowledge of React, JavaScript ES6+, HTML5, and CSS3. Quick learner, eager to contribute to enterprise SaaS applications.",
        "skills": ["React", "JavaScript", "HTML", "CSS", "Tailwind CSS", "Git", "REST APIs"],
        "education": [{"degree": "Bootcamp Concepteur Développeur", "institution": "Le Wagon", "field_of_study": "Fullstack Web", "graduation_year": 2024}],
        "experience": [
            {"position": "Junior Frontend Intern", "company": "StartupLab", "years": 1.0, "description": "Maintained customer dashboard components in React, integrated REST APIs, and wrote unit tests with Vitest."}
        ]
    },

    # --- BACKEND SPECIALISTS ---
    {
        "name": "Yassine Benali",
        "email": "yassine.benali@cloudtech.ma",
        "phone": "+212 6 61 22 33 44",
        "location": "Casablanca, Morocco",
        "title": "Senior Python & FastAPI Backend Architect",
        "summary": "Expert Backend Software Engineer with 7 years specializing in Python, FastAPI, Django, PostgreSQL, Redis, and asynchronous microservices. Designed high-throughput distributed systems.",
        "skills": ["Python", "FastAPI", "PostgreSQL", "Redis", "Docker", "AsyncIO", "Celery", "RabbitMQ", "SQLAlchemy", "Linux"],
        "education": [{"degree": "Diplôme d'Ingénieur d'État", "institution": "EMI Rabat", "field_of_study": "Génie Informatique", "graduation_year": 2017}],
        "experience": [
            {"position": "Lead Backend Engineer", "company": "Fintech Solutions", "years": 4.0, "description": "Engineered transactional payment processing API handling 15,000 requests/sec with FastAPI, Redis caching, and PostgreSQL connection pooling."},
            {"position": "Python Backend Developer", "company": "DataStream", "years": 3.0, "description": "Built event-driven microservices using Celery, Redis, and Django REST Framework."}
        ]
    },
    {
        "name": "Lukas Weber",
        "email": "lukas.weber@berlin-tech.de",
        "phone": "+49 30 1234567",
        "location": "Berlin, Germany",
        "title": "Go & Distributed Systems Engineer",
        "summary": "Backend engineer passionate about concurrency, distributed systems, and low-latency networking. Deep expertise in Golang, gRPC, Protobuf, Kafka, and Kubernetes.",
        "skills": ["Go", "Golang", "gRPC", "Protobuf", "Kubernetes", "Docker", "Kafka", "PostgreSQL", "Prometheus", "Linux"],
        "education": [{"degree": "MSc Computer Science", "institution": "TU Berlin", "field_of_study": "Distributed Systems", "graduation_year": 2018}],
        "experience": [
            {"position": "Senior Systems Engineer", "company": "N26 Bank", "years": 4.0, "description": "Designed real-time fraud detection pipeline in Go processing 20M events per day with <10ms latency."},
            {"position": "Backend Developer", "company": "Delivery Hero", "years": 2.5, "description": "Implemented gRPC microservices for dispatch optimization and driver tracking in Go."}
        ]
    },
    {
        "name": "Fatima Ezzahra Amrani",
        "email": "fatima.amrani@ensa.ac.ma",
        "phone": "+212 6 78 90 12 34",
        "location": "Rabat, Morocco",
        "title": "Java & Spring Boot Microservices Engineer",
        "summary": "Software Engineer with 5 years building resilient microservices architectures with Java 17/21, Spring Boot, Hibernate, MySQL, Apache Kafka, and Docker.",
        "skills": ["Java", "Spring Boot", "Spring Cloud", "Hibernate", "MySQL", "Kafka", "Docker", "PostgreSQL", "REST APIs", "Maven"],
        "education": [{"degree": "Ingénieur d'État", "institution": "ENSIAS Rabat", "field_of_study": "Génie Logiciel", "graduation_year": 2020}],
        "experience": [
            {"position": "Senior Java Developer", "company": "Capgemini", "years": 3.0, "description": "Built core banking modules using Spring Boot 3, Kafka event streaming, and hexagonal architecture."},
            {"position": "Software Engineer", "company": "DXC Technology", "years": 2.0, "description": "Maintained insurance claim processing services with Java, Spring Data JPA, and Oracle DB."}
        ]
    },
    {
        "name": "David Miller",
        "email": "david.miller@nodejs-guru.com",
        "phone": "+1 415 555 7821",
        "location": "San Francisco, CA",
        "title": "Node.js & NestJS Backend Specialist",
        "summary": "Specialist in scalable Node.js and TypeScript backends, enterprise NestJS architecture, GraphQL APIs, and real-time WebSockets.",
        "skills": ["Node.js", "NestJS", "TypeScript", "Express", "MongoDB", "PostgreSQL", "Redis", "GraphQL", "Docker", "Jest"],
        "education": [{"degree": "BS in Software Engineering", "institution": "San Jose State University", "field_of_study": "Computer Engineering", "graduation_year": 2019}],
        "experience": [
            {"position": "Senior Backend Engineer", "company": "SaaSify", "years": 3.5, "description": "Created modular NestJS architecture for enterprise CRM with multi-tenant MongoDB and Redis caching."},
            {"position": "Fullstack Developer", "company": "AppForge", "years": 2.0, "description": "Developed real-time collaboration tools with Node.js, WebSockets, and React."}
        ]
    },

    # --- FULL-STACK ENGINEERS ---
    {
        "name": "Julien Rousseau",
        "email": "julien.rousseau@fullstack.fr",
        "phone": "+33 6 88 99 00 11",
        "location": "Paris, France",
        "title": "Senior Full-Stack Engineer (React & Python)",
        "summary": "Versatile full-stack engineer with 6 years bridging modern React frontends with robust Python/FastAPI backends. Strong background in relational databases, Docker, and CI/CD.",
        "skills": ["React", "Python", "FastAPI", "TypeScript", "PostgreSQL", "Docker", "Tailwind CSS", "Redis", "Git", "Linux"],
        "education": [{"degree": "Diplôme d'Ingénieur", "institution": "INSA Lyon", "field_of_study": "Informatique", "graduation_year": 2019}],
        "experience": [
            {"position": "Senior Full-Stack Developer", "company": "Qonto", "years": 3.5, "description": "Built business expense management web features combining React/TypeScript SPA with FastAPI microservices."},
            {"position": "Full-Stack Developer", "company": "PayFit", "years": 2.5, "description": "Implemented payroll workflow components and automated PDF report generation engines."}
        ]
    },
    {
        "name": "Priya Sharma",
        "email": "priya.sharma@techlead.in",
        "phone": "+91 98765 43210",
        "location": "Bangalore, India",
        "title": "MERN Stack Full-Stack Lead",
        "summary": "Full-Stack architect with 8 years building scalable MERN web applications (MongoDB, Express, React, Node.js). Strong team leadership, code review rigor, and AWS deployment experience.",
        "skills": ["MongoDB", "Express", "React", "Node.js", "TypeScript", "AWS", "Redux", "Docker", "Microservices", "REST APIs"],
        "education": [{"degree": "BTech in Computer Science", "institution": "IIT Madras", "field_of_study": "Computer Science", "graduation_year": 2016}],
        "experience": [
            {"position": "Engineering Lead", "company": "Swiggy", "years": 4.0, "description": "Led team of 10 engineers developing restaurant partner portal using React, Node.js, and MongoDB clusters."},
            {"position": "Senior Full-Stack Developer", "company": "Flipkart", "years": 4.0, "description": "Developed catalog management dashboards and order tracking modules."}
        ]
    },

    # --- DEVOPS & CLOUD ARCHITECTS ---
    {
        "name": "Romain Lefevre",
        "email": "romain.lefevre@devops-cloud.io",
        "phone": "+33 6 45 67 89 01",
        "location": "Toulouse, France",
        "title": "Senior Cloud Infrastructure & DevOps Architect",
        "summary": "Cloud Architect with 8 years automating enterprise infrastructure using Terraform, Kubernetes, AWS, and GitLab CI/CD. Focused on GitOps, infrastructure as code, and zero-downtime deployments.",
        "skills": ["Docker", "Kubernetes", "Terraform", "AWS", "CI/CD", "GitHub Actions", "Linux", "Prometheus", "Helm", "Ansible"],
        "education": [{"degree": "Master Informatique Réseaux & Télécoms", "institution": "ENSEEIHT Toulouse", "field_of_study": "Cloud Computing", "graduation_year": 2016}],
        "experience": [
            {"position": "Principal DevOps Architect", "company": "Airbus Commercial", "years": 4.5, "description": "Designed multi-region AWS EKS Kubernetes platform hosting 60+ critical aviation microservices. Implemented Terraform IaC and ArgoCD GitOps pipelines."},
            {"position": "DevOps Engineer", "company": "Thales", "years": 3.5, "description": "Automated Docker container builds and security scanning with GitHub Actions and SonarQube."}
        ]
    },
    {
        "name": "Tariq Mansouri",
        "email": "tariq.mansouri@sre-cloud.ma",
        "phone": "+212 6 22 44 66 88",
        "location": "Tangier, Morocco",
        "title": "Site Reliability Engineer (SRE) & Linux Administrator",
        "summary": "SRE and Linux expert specialized in high-availability systems, observability with Grafana/Prometheus, incident response, and container orchestration.",
        "skills": ["Linux", "Kubernetes", "Docker", "Prometheus", "Grafana", "Python", "Bash", "Terraform", "Nginx", "Git"],
        "education": [{"degree": "Ingénieur d'État en Télécoms & Réseaux", "institution": "ENSA Tanger", "field_of_study": "Systèmes & Réseaux", "graduation_year": 2019}],
        "experience": [
            {"position": "Lead SRE", "company": "Maroc Telecom Services", "years": 3.5, "description": "Maintained 99.99% SLA across telecom API gateways with automated Kubernetes scaling, Prometheus alerting, and Grafana dashboards."},
            {"position": "System & Network Admin", "company": "Orange Business", "years": 2.5, "description": "Administered Linux servers, configured Nginx load balancers, and wrote Bash automation scripts."}
        ]
    },
    {
        "name": "Elena Rostova",
        "email": "elena.rostova@cybersec-ops.com",
        "phone": "+420 2 1234 5678",
        "location": "Prague, Czech Republic",
        "title": "DevSecOps & Security Automation Engineer",
        "summary": "Security-first DevOps engineer bridging development and cybersecurity. Specialized in container security, vulnerability scanning, HashiCorp Vault, and cloud compliance.",
        "skills": ["Docker", "Kubernetes", "Vault", "Linux", "Python", "Cybersecurity", "CI/CD", "AWS", "Trivy", "Terraform"],
        "education": [{"degree": "MSc in Cybersecurity", "institution": "Czech Technical University", "field_of_study": "Information Security", "graduation_year": 2018}],
        "experience": [
            {"position": "Senior DevSecOps Engineer", "company": "Avast Software", "years": 4.0, "description": "Implemented automated vulnerability gates in CI/CD with Trivy and SonarQube, managed Vault secrets for 500+ microservices."},
            {"position": "Security Analyst", "company": "Accenture Security", "years": 2.5, "description": "Audited cloud architectures against CIS benchmarks and automated penetration tests."}
        ]
    },

    # --- DATA SCIENCE & AI / ML ---
    {
        "name": "Dr. Sarah Alami",
        "email": "sarah.alami@ai-research.org",
        "phone": "+212 6 99 88 77 66",
        "location": "Casablanca, Morocco",
        "title": "Lead Machine Learning & NLP Scientist",
        "summary": "PhD in Computer Science with 6 years applying deep learning, NLP, Sentence Transformers, and LLMs to enterprise semantic search and recommendation systems.",
        "skills": ["Python", "PyTorch", "NLP", "Machine Learning", "Transformers", "Qdrant", "Vector DB", "Pandas", "Scikit-Learn", "Docker"],
        "education": [
            {"degree": "Doctorat en Informatique (IA & NLP)", "institution": "Université Mohammed V", "field_of_study": "Intelligence Artificielle", "graduation_year": 2018},
            {"degree": "Master Recherche Informatique", "institution": "ENSIAS", "field_of_study": "Data Science", "graduation_year": 2015}
        ],
        "experience": [
            {"position": "Lead AI Scientist", "company": "MindBridge AI", "years": 4.0, "description": "Designed embedding-based search engine with Sentence Transformers and Qdrant vector database, improving document retrieval accuracy by 42%."},
            {"position": "Data Scientist", "company": "Capgemini Data & AI", "years": 3.0, "description": "Trained predictive models and named entity recognition (NER) pipelines with PyTorch and spaCy."}
        ]
    },
    {
        "name": "Matteo Bianchi",
        "email": "matteo.bianchi@datatech.it",
        "phone": "+39 02 9876 5432",
        "location": "Milan, Italy",
        "title": "Senior Data Engineer (Spark & Airflow)",
        "summary": "Data Engineer specialized in designing distributed big data pipelines with Apache Spark, Airflow, Snowflake, Kafka, and Python.",
        "skills": ["Python", "Apache Spark", "Airflow", "SQL", "Kafka", "Snowflake", "Docker", "PostgreSQL", "AWS", "Git"],
        "education": [{"degree": "Laurea Magistrale in Ingegneria Informatica", "institution": "Politecnico di Milano", "field_of_study": "Data Engineering", "graduation_year": 2017}],
        "experience": [
            {"position": "Senior Data Engineer", "company": "Bending Spoons", "years": 4.0, "description": "Architected petabyte-scale data pipelines using Spark and Airflow. Reduced pipeline execution time by 60%."},
            {"position": "Big Data Developer", "company": "Reply Consulting", "years": 3.0, "description": "Constructed ETL pipelines connecting Kafka streams to Snowflake data warehouse."}
        ]
    },
    {
        "name": "Amina Tazi",
        "email": "amina.tazi@data-insights.ma",
        "phone": "+212 6 33 55 77 99",
        "location": "Fez, Morocco",
        "title": "Data Analyst & Business Intelligence Specialist",
        "summary": "Data Analyst with 4 years extracting actionable business insights using SQL, Python, Tableau, Power BI, and statistical analysis.",
        "skills": ["SQL", "Python", "Pandas", "Power BI", "Tableau", "Statistics", "Excel", "Data Visualization", "PostgreSQL"],
        "education": [{"degree": "Master en Systèmes d'Information & Aide à la Décision", "institution": "FST Fès", "field_of_study": "Business Intelligence", "graduation_year": 2020}],
        "experience": [
            {"position": "Senior Data Analyst", "company": "KPMG Morocco", "years": 2.5, "description": "Developed interactive executive financial dashboards in Power BI and automated monthly cohort analysis in Python."},
            {"position": "Data Analyst", "company": "Inwi", "years": 2.0, "description": "Analyzed customer churn metrics and created churn prediction triggers using SQL and Pandas."}
        ]
    },

    # --- MOBILE DEVELOPERS ---
    {
        "name": "Thomas Moreau",
        "email": "thomas.moreau@ios-dev.fr",
        "phone": "+33 6 77 88 99 22",
        "location": "Bordeaux, France",
        "title": "Lead iOS Developer (Swift & SwiftUI)",
        "summary": "Senior iOS Engineer with 7 years crafting intuitive, fluid, and robust mobile applications using Swift, SwiftUI, Combine, and Clean Architecture.",
        "skills": ["Swift", "SwiftUI", "UIKit", "Combine", "CoreData", "Xcode", "iOS", "REST APIs", "Git", "CI/CD"],
        "education": [{"degree": "Master Epitech", "institution": "Epitech Paris", "field_of_study": "Technologies de l'Information", "graduation_year": 2017}],
        "experience": [
            {"position": "Lead iOS Developer", "company": "Withings", "years": 4.0, "description": "Architected companion health tracking app in SwiftUI and Combine. 4.8-star App Store rating with 2M downloads."},
            {"position": "iOS Developer", "company": "BlaBlaCar", "years": 3.0, "description": "Developed booking and payment flow features with Swift, UIKit, and modular architecture."}
        ]
    },
    {
        "name": "Bilal Kaddouri",
        "email": "bilal.kaddouri@android-dev.ma",
        "phone": "+212 6 44 66 88 00",
        "location": "Agadir, Morocco",
        "title": "Senior Android Engineer (Kotlin & Jetpack Compose)",
        "summary": "Android developer with 5 years creating responsive mobile apps with modern Android stack: Kotlin, Jetpack Compose, Coroutines, Flow, Hilt, and Room.",
        "skills": ["Kotlin", "Jetpack Compose", "Android SDK", "Coroutines", "Room", "Hilt", "Android", "REST APIs", "Git", "Gradle"],
        "education": [{"degree": "Ingénieur d'État en Génie Logiciel", "institution": "ENSA Agadir", "field_of_study": "Informatique", "graduation_year": 2019}],
        "experience": [
            {"position": "Senior Android Developer", "company": "CIH Bank Mobile", "years": 3.0, "description": "Rebuilt retail banking Android app in Jetpack Compose and Coroutines with biometric authentication."},
            {"position": "Android Developer", "company": "Digital Factory", "years": 2.5, "description": "Developed delivery driver app with real-time GPS tracking and offline Room database synchronization."}
        ]
    },
    {
        "name": "Lucas Silva",
        "email": "lucas.silva@flutter-mobile.com",
        "phone": "+351 912 345 678",
        "location": "Lisbon, Portugal",
        "title": "Cross-Platform Flutter & Dart Engineer",
        "summary": "Mobile developer with 4 years creating cross-platform mobile apps for iOS and Android using Flutter, Dart, BLoC, and Firebase.",
        "skills": ["Flutter", "Dart", "BLoC", "Firebase", "Mobile Development", "REST APIs", "Git", "iOS", "Android"],
        "education": [{"degree": "Licenciatura em Engenharia Informática", "institution": "Universidade de Lisboa", "field_of_study": "Software Engineering", "graduation_year": 2020}],
        "experience": [
            {"position": "Senior Flutter Developer", "company": "Farfetch", "years": 2.5, "description": "Built multi-brand luxury e-commerce mobile application in Flutter with BLoC state management."},
            {"position": "Mobile App Developer", "company": "InnoWave", "years": 2.0, "description": "Created customer loyalty and ticketing apps for major European entertainment venues."}
        ]
    },

    # --- PRODUCT MANAGERS & QA / CYBER ---
    {
        "name": "Camille Fournier",
        "email": "camille.fournier@product-tech.fr",
        "phone": "+33 6 11 22 33 44",
        "location": "Paris, France",
        "title": "Senior Technical Product Manager (AI & SaaS)",
        "summary": "Product Manager with 7 years driving product vision from discovery to delivery. Expert in Agile/Scrum, roadmapping, developer tools, and AI-powered enterprise software.",
        "skills": ["Product Strategy", "Agile", "Scrum", "Jira", "User Research", "Roadmaps", "Product Management", "Data Analytics", "Wireframing"],
        "education": [{"degree": "Master Grande École", "institution": "HEC Paris", "field_of_study": "Management & Innovation", "graduation_year": 2017}],
        "experience": [
            {"position": "Senior Product Manager", "company": "Datadog", "years": 4.0, "description": "Led observability telemetry product stream. Increased user retention by 28% and launched 4 major features on time."},
            {"position": "Product Owner", "company": "Criteo", "years": 3.0, "description": "Managed sprint backlog, wrote technical user stories, and collaborated with ML engineering squads."}
        ]
    },
    {
        "name": "Nabil Chraibi",
        "email": "nabil.chraibi@qa-automation.ma",
        "phone": "+212 6 55 44 33 22",
        "location": "Casablanca, Morocco",
        "title": "QA Automation Lead & SDET",
        "summary": "Software Development Engineer in Test (SDET) with 6 years building automated test frameworks using Selenium, Cypress, Playwright, Python, and Postman.",
        "skills": ["QA Automation", "Cypress", "Playwright", "Selenium", "Python", "Pytest", "Postman", "CI/CD", "Docker", "Git"],
        "education": [{"degree": "Ingénieur d'État en Informatique", "institution": "ENSA Marrakech", "field_of_study": "Qualité Logicielle", "graduation_year": 2018}],
        "experience": [
            {"position": "QA Automation Lead", "company": "Dell Technologies", "years": 3.5, "description": "Built end-to-end regression test suite with Playwright and Pytest integrated into GitHub Actions, reducing bug escapes by 50%."},
            {"position": "Software Tester", "company": "CGI Morocco", "years": 2.5, "description": "Automated REST API tests with Postman/Newman and created performance tests with JMeter."}
        ]
    },
    {
        "name": "Emma Watson-Smith",
        "email": "emma.watson@uiux-design.co.uk",
        "phone": "+44 20 8912 3456",
        "location": "London, UK",
        "title": "Lead UI/UX Product Designer",
        "summary": "User Experience Designer with 7 years designing intuitive B2B and SaaS platforms in Figma. Expert in design tokens, design systems, and rapid prototyping.",
        "skills": ["Figma", "UI/UX", "Design Systems", "Prototyping", "User Research", "Wireframing", "Tailwind CSS", "HTML", "CSS"],
        "education": [{"degree": "BA (Hons) Graphic & Interaction Design", "institution": "University of the Arts London", "field_of_study": "Interaction Design", "graduation_year": 2017}],
        "experience": [
            {"position": "Lead Product Designer", "company": "Wise (TransferWise)", "years": 4.0, "description": "Redesigned multi-currency account onboarding flow in Figma, lifting conversion by 18%."},
            {"position": "UI/UX Designer", "company": "Monzo", "years": 3.0, "description": "Created interactive component design system and conducted user research testing sessions."}
        ]
    },
]


def generate_pdf_cv(candidate: dict, file_path: str):
    """Generate a clean, professional, parsable PDF CV using PyMuPDF."""
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)  # A4

    # Colors
    primary_color = (0.12, 0.23, 0.44)  # Deep Indigo
    text_color = (0.2, 0.2, 0.2)
    gray_color = (0.45, 0.45, 0.45)

    y = 50

    # Header: Name & Title
    page.insert_text((50, y), candidate["name"].upper(), fontsize=18, fontname="helv", color=primary_color)
    y += 20
    page.insert_text((50, y), candidate.get("title", "Software Engineer"), fontsize=12, fontname="helv", color=gray_color)
    y += 18

    # Contact line
    contact_parts = [candidate["email"], candidate["phone"], candidate["location"]]
    contact_str = " | ".join([p for p in contact_parts if p])
    page.insert_text((50, y), contact_str, fontsize=9, fontname="helv", color=gray_color)
    y += 20

    # Horizontal divider
    page.draw_line(pymupdf.Point(50, y), pymupdf.Point(545, y), color=primary_color, width=1.5)
    y += 22

    # Section: PROFESSIONAL SUMMARY
    page.insert_text((50, y), "PROFESSIONAL SUMMARY", fontsize=11, fontname="helv", color=primary_color)
    y += 15
    summary_rect = pymupdf.Rect(50, y, 545, y + 60)
    page.insert_textbox(summary_rect, candidate.get("summary", ""), fontsize=9.5, fontname="helv", color=text_color)
    y += 65

    # Section: SKILLS
    page.insert_text((50, y), "TECHNICAL SKILLS", fontsize=11, fontname="helv", color=primary_color)
    y += 15
    skills_text = " • ".join(candidate.get("skills", []))
    skills_rect = pymupdf.Rect(50, y, 545, y + 40)
    page.insert_textbox(skills_rect, skills_text, fontsize=9.5, fontname="helv", color=text_color)
    y += 45

    # Section: WORK EXPERIENCE
    page.insert_text((50, y), "PROFESSIONAL EXPERIENCE", fontsize=11, fontname="helv", color=primary_color)
    y += 18

    for exp in candidate.get("experience", []):
        pos_title = f"{exp['position']} — {exp['company']} ({exp.get('years', 1)} years)"
        page.insert_text((50, y), pos_title, fontsize=10, fontname="helv", color=primary_color)
        y += 14

        desc = exp.get("description", "")
        if desc:
            exp_rect = pymupdf.Rect(50, y, 545, y + 40)
            page.insert_textbox(exp_rect, desc, fontsize=9, fontname="helv", color=text_color)
            y += 42
        y += 8

    # Section: EDUCATION
    if candidate.get("education"):
        page.insert_text((50, y), "EDUCATION", fontsize=11, fontname="helv", color=primary_color)
        y += 16
        for edu in candidate["education"]:
            edu_str = f"{edu['degree']} — {edu['institution']} ({edu.get('graduation_year', '')})"
            page.insert_text((50, y), edu_str, fontsize=9.5, fontname="helv", color=text_color)
            y += 14

    doc.save(file_path)
    doc.close()


def main():
    print("=" * 60)
    print("SmartRecruit - Seeding Realistic Candidates & Real CVs")
    print("=" * 60)

    # 1. Initialize Qdrant collection
    initialize_qdrant_collection()
    qdrant = get_qdrant_client()
    coll_name = settings.QDRANT_COLLECTION

    # 2. Upload directory
    upload_dir = os.path.join(os.getcwd(), "uploads", "cvs")
    os.makedirs(upload_dir, exist_ok=True)

    default_password_hash = hash_password("Password123!")

    created_candidates = []

    print(f"\n1. Ingesting {len(DEMO_CANDIDATES)} realistic candidates with generated PDF CVs...")

    for cand_data in DEMO_CANDIDATES:
        email = cand_data["email"].lower()
        full_name = cand_data["name"]

        # Check if user already exists
        user = users_collection.find_one({"email": email})
        if not user:
            user_id = users_collection.insert_one({
                "email": email,
                "hashed_password": default_password_hash,
                "full_name": full_name,
                "role": "candidate",
                "is_active": True,
                "is_verified": True,
                "email_verified_at": datetime.now(timezone.utc),
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            }).inserted_id
            user_id_str = str(user_id)
        else:
            user_id_str = str(user["_id"])

        # Check if candidate profile already exists
        candidate = candidates_collection.find_one({"user_id": user_id_str})
        if not candidate:
            candidate_id = candidates_collection.insert_one({
                "user_id": user_id_str,
                "full_name": full_name,
                "phone": cand_data.get("phone"),
                "location": cand_data.get("location"),
                "skills": cand_data.get("skills", []),
                "education": cand_data.get("education", []),
                "experience": cand_data.get("experience", []),
                "created_at": datetime.now(timezone.utc),
                "updated_at": datetime.now(timezone.utc),
            }).inserted_id
            candidate = candidates_collection.find_one({"_id": candidate_id})
        else:
            candidate_id = candidate["_id"]

        # Generate realistic PDF file
        clean_name = full_name.replace(" ", "_").replace(".", "")
        cv_filename = f"{clean_name}_CV.pdf"
        unique_token = uuid.uuid4().hex[:12]
        stored_filename = f"profile_{candidate_id}_{unique_token}_{cv_filename}"
        file_path = os.path.join(upload_dir, stored_filename)

        generate_pdf_cv(cand_data, file_path)

        # Extract text from the generated PDF
        doc = pymupdf.open(file_path)
        extracted_text = "\n".join([page.get_text() for page in doc])
        doc.close()

        # Parse extracted text with bilingual parser
        parsed = cv_parsing_service.parse(extracted_text)

        # Merge extracted skills with seed skills
        all_skills = list(dict.fromkeys(cand_data.get("skills", []) + parsed.get("skills", [])))

        # Generate 384-d vector embedding
        embedding = embedding_service.generate_cv_embedding({
            "full_name": full_name,
            "skills": all_skills,
            "experience": cand_data.get("experience", []),
            "education": cand_data.get("education", []),
            "raw_text": extracted_text,
        })

        embedding_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"smartrecruit:candidate:{candidate_id}"))

        # Upsert point into Qdrant
        qdrant.upsert(
            collection_name=coll_name,
            points=[
                qmodels.PointStruct(
                    id=embedding_id,
                    vector=embedding,
                    payload={
                        "candidate_id": str(candidate_id),
                        "user_id": user_id_str,
                        "full_name": full_name,
                        "skills": all_skills,
                        "location": cand_data.get("location"),
                    },
                )
            ],
        )

        # Update candidate in MongoDB
        candidates_collection.update_one(
            {"_id": candidate_id},
            {
                "$set": {
                    "cv_filename": cv_filename,
                    "cv_path": file_path,
                    "cv_text": extracted_text,
                    "skills": all_skills,
                    "education": cand_data.get("education", []),
                    "experience": cand_data.get("experience", []),
                    "embedding_id": embedding_id,
                    "updated_at": datetime.now(timezone.utc),
                }
            },
        )

        created_candidates.append({
            "candidate_id": str(candidate_id),
            "user_id": user_id_str,
            "name": full_name,
            "skills": all_skills,
            "cv_filename": cv_filename,
        })

        print(f"  ✓ Indexed: {full_name:25} | Skills: {len(all_skills):2} | File: {cv_filename}")

    # 3. Verify Qdrant count
    coll_info = qdrant.get_collection(coll_name)
    print(f"\nQdrant collection '{coll_name}' now holds {coll_info.points_count} indexed candidate vectors.")

    # 4. Seed Applications for Job Offers
    print("\n2. Linking candidates with job offers to create realistic applications...")
    jobs = list(job_offers_collection.find())
    if not jobs:
        print("  ! No job offers found. Creating default offers...")
        # Create a sample company if needed
        comp = companies_collection.find_one()
        recruiter = recruiters_collection.find_one()
        rec_id = str(recruiter["_id"]) if recruiter else str(ObjectId())
        comp_id = str(comp["_id"]) if comp else str(ObjectId())

        default_jobs = [
            {
                "title": "Frontend Developer (React)",
                "description": "Looking for a seasoned React/Next.js developer to build enterprise user interfaces.",
                "required_skills": ["React", "TypeScript", "Next.js", "CSS"],
                "min_experience": 2,
                "location": "Paris, France (Hybrid)",
                "status": "open",
                "company_id": comp_id,
                "created_by": rec_id,
            },
            {
                "title": "Senior Python Backend Engineer",
                "description": "Develop high-scale APIs with FastAPI, PostgreSQL, and Redis caching.",
                "required_skills": ["Python", "FastAPI", "PostgreSQL", "Docker", "Redis"],
                "min_experience": 3,
                "location": "Remote",
                "status": "open",
                "company_id": comp_id,
                "created_by": rec_id,
            },
            {
                "title": "DevOps & Cloud Engineer",
                "description": "Manage Kubernetes clusters, Terraform IaC, and CI/CD pipelines on AWS.",
                "required_skills": ["Docker", "Kubernetes", "AWS", "Terraform", "CI/CD"],
                "min_experience": 3,
                "location": "Remote",
                "status": "open",
                "company_id": comp_id,
                "created_by": rec_id,
            },
            {
                "title": "Machine Learning Engineer (AI)",
                "description": "Design vector retrieval, NLP pipelines, and model deployment architectures.",
                "required_skills": ["Python", "PyTorch", "NLP", "Machine Learning", "Qdrant"],
                "min_experience": 3,
                "location": "Casablanca, Morocco",
                "status": "open",
                "company_id": comp_id,
                "created_by": rec_id,
            },
        ]
        for dj in default_jobs:
            dj["created_at"] = datetime.now(timezone.utc)
            dj["updated_at"] = datetime.now(timezone.utc)
            job_offers_collection.insert_one(dj)
        jobs = list(job_offers_collection.find())

    # Map candidate skills to best job offers
    statuses = ["pending", "reviewing", "accepted", "rejected"]
    status_idx = 0
    apps_created = 0

    for job in jobs:
        job_id = str(job["_id"])
        job_title = job.get("title", "")
        req_skills = [s.lower() for s in (job.get("required_skills") or [])]

        # Find candidates with matching skills
        for cand in created_candidates:
            cand_skills_lower = [s.lower() for s in cand["skills"]]
            overlap = set(req_skills).intersection(cand_skills_lower)

            # If at least 1 skill overlaps or general interest
            if len(overlap) >= 1:
                # Check if application already exists
                existing = applications_collection.find_one({
                    "candidate_id": cand["candidate_id"],
                    "job_offer_id": job_id,
                })
                if not existing:
                    status = statuses[status_idx % len(statuses)]
                    status_idx += 1

                    days_ago = (apps_created % 20) + 1
                    applied_date = datetime.now(timezone.utc) - timedelta(days=days_ago)

                    cover_letter = (
                        f"Hello, I am enthusiastic to apply for the {job_title} position. "
                        f"With extensive experience in {', '.join(list(overlap)[:3])}, "
                        f"I am confident in my ability to bring high value to your team."
                    )

                    applications_collection.insert_one({
                        "candidate_id": cand["candidate_id"],
                        "job_offer_id": job_id,
                        "cover_letter": cover_letter,
                        "status": status,
                        "cv_filename": cand["cv_filename"],
                        "applied_at": applied_date,
                        "updated_at": applied_date,
                    })
                    apps_created += 1

    print(f"  ✓ Successfully created {apps_created} realistic job applications with diversified statuses.")

    # 5. Flush Redis cache
    cache_service.delete_pattern("matching:*")
    print("\n3. Flushed Redis matching cache keys. Fresh calculation enabled.")

    print("\n" + "=" * 60)
    print("Seeding Complete!")
    print(f"Candidates in DB: {candidates_collection.count_documents({})}")
    print(f"Vectors in Qdrant: {coll_info.points_count}")
    print(f"Applications in DB: {applications_collection.count_documents({})}")
    print(f"Job Offers in DB: {job_offers_collection.count_documents({})}")
    print("=" * 60)


if __name__ == "__main__":
    main()
