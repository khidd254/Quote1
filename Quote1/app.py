#!/usr/bin/env python3
"""
Voltmatic Energy Solutions - Solar Quotation Management System
Professional multi-user system with authentication
"""

from fastapi import FastAPI, Request, Form, Depends, HTTPException, status
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, ForeignKey, Boolean, Text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session, relationship
from sqlalchemy.sql import func
from passlib.context import CryptContext
from jose import JWTError, jwt
from datetime import datetime, timedelta
from typing import Optional
import os
import json
from dotenv import load_dotenv

# Silence SQLAlchemy warnings
os.environ['SQLALCHEMY_SILENCE_UBER_WARNING'] = '1'
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from io import BytesIO
import enum

# Load environment variables
load_dotenv()

# Security
SECRET_KEY = os.getenv("SECRET_KEY", "voltmatic-energy-solutions-secret-key-2024")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()

# Database setup
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./voltmatic_system.db")
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# FastAPI app
app = FastAPI(title="Voltmatic Energy Solutions", description="Professional Solar Quotation Management System")
templates = Jinja2Templates(directory="templates")

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Enums
class UserRole(enum.Enum):
    ADMIN = "admin"
    EMPLOYEE = "employee"
    MANAGER = "manager"

class PropertyType(enum.Enum):
    BUNGALOW = "bungalow"
    MANSION = "mansion"
    APARTMENT = "apartment"
    COMMERCIAL = "commercial"
    OTHER = "other"

class KPLCAvailability(enum.Enum):
    YES = "yes"
    NO = "no"
    INTERMITTENT = "intermittent"

class RoofMaterial(enum.Enum):
    CONCRETE = "concrete"
    IRON_SHEET = "iron_sheet"
    TILES = "tiles"
    ASBESTOS = "asbestos"
    OTHER = "other"

class BackupPower(enum.Enum):
    NONE = "none"
    GENERATOR = "generator"
    UPS = "ups"
    INVERTER = "inverter"
    OTHER = "other"

class BatteryBackup(enum.Enum):
    NONE = "none"
    BASIC = "basic"
    STANDARD = "standard"
    EXTENDED = "extended"

class InstallationTimeline(enum.Enum):
    IMMEDIATE = "immediate"
    SHORT_TERM = "short_term"
    MEDIUM_TERM = "medium_term"
    LONG_TERM = "long_term"

# Database Models
class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    full_name = Column(String, nullable=False)
    hashed_password = Column(String, nullable=False)
    role = Column(String, default="employee")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    clients = relationship("Client", back_populates="assigned_employee")
    site_visits = relationship("SiteVisit", back_populates="employee")

class Client(Base):
    __tablename__ = "clients"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String)
    phone = Column(String, nullable=False)
    address = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)
    assigned_employee_id = Column(Integer, ForeignKey("users.id"))
    
    # Relationships
    assigned_employee = relationship("User", back_populates="clients")
    site_visits = relationship("SiteVisit", back_populates="client")

class SiteVisit(Base):
    __tablename__ = "site_visits"
    
    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False)
    employee_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    visit_date = Column(DateTime, default=datetime.utcnow)
    
    # Property Information
    property_type = Column(String, nullable=False)
    bedrooms = Column(Integer)
    monthly_bill = Column(Float)
    system_size = Column(Float)  # in kW
    quotation_amount = Column(Float)  # in KSh
    budget_range = Column(String)
    notes = Column(String(1000))
    
    # Additional fields
    kplc_available = Column(String)
    roof_material = Column(String)
    backup_power = Column(String)
    appliances = Column(String)
    battery_backup = Column(String)
    installation_timeline = Column(String)
    
    # Additional Information
    
    # Relationships
    client = relationship("Client", back_populates="site_visits")
    employee = relationship("User", back_populates="site_visits")

# Pydantic Models (removed for simplicity - using form data directly)

# Create tables
Base.metadata.create_all(bind=engine)

# Dependency to get database session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Authentication functions
def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security), db: Session = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(credentials.credentials, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    user = db.query(User).filter(User.email == email).first()
    if user is None:
        raise credentials_exception
    return user

# Routes
@app.get("/", response_class=HTMLResponse)
async def landing_page(request: Request):
    return templates.TemplateResponse("landing.html", {"request": request})

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})

@app.post("/login", response_class=HTMLResponse)
async def login(request: Request, email: str = Form(...), password: str = Form(...), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(password, user.hashed_password):
        return templates.TemplateResponse("login.html", {
            "request": request, 
            "error": "Invalid email or password",
            "email": email
        })
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.email}, expires_delta=access_token_expires
    )
    
    response = RedirectResponse(url="/dashboard", status_code=303)
    response.set_cookie(key="access_token", value=f"Bearer {access_token}", httponly=True)
    return response

@app.get("/signup", response_class=HTMLResponse)
async def signup_page(request: Request):
    return templates.TemplateResponse("signup.html", {"request": request})

@app.post("/signup", response_class=HTMLResponse)
async def signup(request: Request, full_name: str = Form(...), email: str = Form(...), 
                role: str = Form(...), password: str = Form(...), 
                confirm_password: str = Form(...), db: Session = Depends(get_db)):
    
    # Validation
    if password != confirm_password:
        return templates.TemplateResponse("signup.html", {
            "request": request,
            "error": "Passwords do not match",
            "full_name": full_name,
            "email": email,
            "role": role
        })
    
    # Check if user already exists
    if db.query(User).filter(User.email == email).first():
        return templates.TemplateResponse("signup.html", {
            "request": request,
            "error": "Email already registered",
            "full_name": full_name,
            "role": role
        })
    
    # Create user
    hashed_password = get_password_hash(password)
    user = User(
        email=email,
        full_name=full_name,
        hashed_password=hashed_password,
        role=role
    )
    
    db.add(user)
    db.commit()
    db.refresh(user)
    
    return templates.TemplateResponse("signup.html", {
        "request": request,
        "success": "Account created successfully! You can now login."
    })

def get_current_user_from_cookie(request: Request, db: Session = Depends(get_db)):
    token = request.cookies.get("access_token")
    if not token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    try:
        token = token.replace("Bearer ", "")
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise HTTPException(status_code=401, detail="Invalid token")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")
    
    user = db.query(User).filter(User.email == email).first()
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")
    return user

@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard(request: Request, current_user: User = Depends(get_current_user_from_cookie), db: Session = Depends(get_db)):
    # Get user's clients
    clients = db.query(Client).filter(Client.assigned_employee_id == current_user.id).all()
    
    # Get recent site visits
    recent_visits = db.query(SiteVisit).filter(SiteVisit.employee_id == current_user.id).order_by(SiteVisit.visit_date.desc()).limit(5).all()
    
    # Calculate stats
    total_clients = len(clients)
    total_visits = db.query(SiteVisit).filter(SiteVisit.employee_id == current_user.id).count()
    month_visits = db.query(SiteVisit).filter(
        SiteVisit.employee_id == current_user.id,
        SiteVisit.visit_date >= datetime.utcnow().replace(day=1)
    ).count()
    total_quotes = db.query(SiteVisit).filter(SiteVisit.employee_id == current_user.id).with_entities(SiteVisit.quotation_amount).all()
    total_quotes_sum = sum([q[0] for q in total_quotes]) if total_quotes else 0
    
    stats = {
        "total_clients": total_clients,
        "total_visits": total_visits,
        "month_visits": month_visits,
        "total_quotes": total_quotes_sum
    }
    
    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "current_user": current_user,
        "clients": clients,
        "recent_visits": recent_visits,
        "stats": stats
    })

# Client Management Routes
@app.get("/clients/new", response_class=HTMLResponse)
async def new_client_form(request: Request, current_user: User = Depends(get_current_user_from_cookie)):
    return templates.TemplateResponse("client_form.html", {"request": request})

@app.post("/clients/new", response_class=HTMLResponse)
async def create_client(request: Request, name: str = Form(...), phone: str = Form(...), 
                       email: str = Form(""), address: str = Form(""),
                       current_user: User = Depends(get_current_user_from_cookie), 
                       db: Session = Depends(get_db)):
    try:
        client = Client(
            name=name,
            phone=phone,
            email=email if email else None,
            address=address if address else None,
            assigned_employee_id=current_user.id
        )
        db.add(client)
        db.commit()
        db.refresh(client)
        return RedirectResponse(url=f"/clients/{client.id}", status_code=303)
    except Exception as e:
        return templates.TemplateResponse("client_form.html", {
            "request": request,
            "error": str(e),
            "name": name,
            "phone": phone,
            "email": email,
            "address": address
        })

@app.get("/clients/{client_id}", response_class=HTMLResponse)
async def client_detail(request: Request, client_id: int, 
                       current_user: User = Depends(get_current_user_from_cookie),
                       db: Session = Depends(get_db)):
    client = db.query(Client).filter(
        Client.id == client_id,
        Client.assigned_employee_id == current_user.id
    ).first()
    
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    
    return templates.TemplateResponse("client_detail.html", {
        "request": request,
        "client": client
    })

# Site Visit Routes
@app.get("/clients/{client_id}/site-visits/new", response_class=HTMLResponse)
async def new_site_visit_form(request: Request, client_id: int,
                             current_user: User = Depends(get_current_user_from_cookie),
                             db: Session = Depends(get_db)):
    client = db.query(Client).filter(
        Client.id == client_id,
        Client.assigned_employee_id == current_user.id
    ).first()
    
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    
    return templates.TemplateResponse("site_visit_form.html", {
        "request": request,
        "client": client
    })

@app.post("/clients/{client_id}/site-visits/new", response_class=HTMLResponse)
async def create_site_visit(request: Request, client_id: int,
                           property_type: str = Form(...),
                           bedrooms: int = Form(...),
                           kplc_available: str = Form(...),
                           roof_material: str = Form(...),
                           monthly_bill: float = Form(...),
                           backup_power: str = Form(...),
                           appliances: str = Form(None),
                           system_size: float = Form(...),
                           battery_backup: str = Form(...),
                           installation_timeline: str = Form(...),
                           budget_range: str = Form(...),
                           quotation_amount: float = Form(...),
                           notes: str = Form(None),
                           current_user: User = Depends(get_current_user_from_cookie),
                           db: Session = Depends(get_db)):
    try:
        # Verify client belongs to current user
        client = db.query(Client).filter(
            Client.id == client_id,
            Client.assigned_employee_id == current_user.id
        ).first()
        
        if not client:
            raise HTTPException(status_code=404, detail="Client not found")
        
        # Create site visit
        site_visit = SiteVisit(
            client_id=client_id,
            employee_id=current_user.id,
            property_type=property_type,
            bedrooms=bedrooms,
            kplc_available=kplc_available,
            roof_material=roof_material,
            monthly_bill=monthly_bill,
            backup_power=backup_power,
            appliances=appliances or "",
            system_size=system_size,
            battery_backup=battery_backup,
            installation_timeline=installation_timeline,
            budget_range=budget_range,
            quotation_amount=quotation_amount,
            notes=notes or "",
            visit_date=datetime.utcnow()
        )
        
        db.add(site_visit)
        db.commit()
        db.refresh(site_visit)
        
        return RedirectResponse(url=f"/clients/{client_id}", status_code=303)
        
    except Exception as e:
        return templates.TemplateResponse("site_visit_form.html", {
            "request": request,
            "client": client,
            "error": str(e)
        })

# Settings Routes
@app.get("/settings", response_class=HTMLResponse)
async def settings_page(request: Request, current_user: User = Depends(get_current_user_from_cookie), db: Session = Depends(get_db)):
    # Calculate stats for settings page
    total_clients = db.query(Client).filter(Client.assigned_employee_id == current_user.id).count()
    total_visits = db.query(SiteVisit).filter(SiteVisit.employee_id == current_user.id).count()
    total_quotes = db.query(SiteVisit).filter(SiteVisit.employee_id == current_user.id).with_entities(SiteVisit.quotation_amount).all()
    total_quotes_sum = sum([q[0] for q in total_quotes]) if total_quotes else 0
    
    stats = {
        "total_clients": total_clients,
        "total_visits": total_visits,
        "total_quotes": total_quotes_sum
    }
    
    return templates.TemplateResponse("settings.html", {
        "request": request,
        "current_user": current_user,
        "stats": stats
    })

@app.post("/settings/profile", response_class=HTMLResponse)
async def update_profile(request: Request, full_name: str = Form(...), email: str = Form(...),
                        current_user: User = Depends(get_current_user_from_cookie), db: Session = Depends(get_db)):
    try:
        # Check if email is already taken by another user
        existing_user = db.query(User).filter(User.email == email, User.id != current_user.id).first()
        if existing_user:
            raise Exception("Email already in use by another account")
        
        current_user.full_name = full_name
        current_user.email = email
        db.commit()
        
        # Calculate stats
        total_clients = db.query(Client).filter(Client.assigned_employee_id == current_user.id).count()
        total_visits = db.query(SiteVisit).filter(SiteVisit.employee_id == current_user.id).count()
        total_quotes = db.query(SiteVisit).filter(SiteVisit.employee_id == current_user.id).with_entities(SiteVisit.quotation_amount).all()
        total_quotes_sum = sum([q[0] for q in total_quotes]) if total_quotes else 0
        
        stats = {
            "total_clients": total_clients,
            "total_visits": total_visits,
            "total_quotes": total_quotes_sum
        }
        
        return templates.TemplateResponse("settings.html", {
            "request": request,
            "current_user": current_user,
            "stats": stats,
            "success": "Profile updated successfully!"
        })
    except Exception as e:
        # Calculate stats for error case
        total_clients = db.query(Client).filter(Client.assigned_employee_id == current_user.id).count()
        total_visits = db.query(SiteVisit).filter(SiteVisit.employee_id == current_user.id).count()
        total_quotes = db.query(SiteVisit).filter(SiteVisit.employee_id == current_user.id).with_entities(SiteVisit.quotation_amount).all()
        total_quotes_sum = sum([q[0] for q in total_quotes]) if total_quotes else 0
        
        stats = {
            "total_clients": total_clients,
            "total_visits": total_visits,
            "total_quotes": total_quotes_sum
        }
        
        return templates.TemplateResponse("settings.html", {
            "request": request,
            "current_user": current_user,
            "stats": stats,
            "error": str(e)
        })

@app.post("/settings/password", response_class=HTMLResponse)
async def change_password(request: Request, current_password: str = Form(...), 
                         new_password: str = Form(...), confirm_password: str = Form(...),
                         current_user: User = Depends(get_current_user_from_cookie), db: Session = Depends(get_db)):
    try:
        # Verify current password
        if not verify_password(current_password, current_user.hashed_password):
            raise Exception("Current password is incorrect")
        
        # Check if new passwords match
        if new_password != confirm_password:
            raise Exception("New passwords do not match")
        
        # Update password
        current_user.hashed_password = get_password_hash(new_password)
        db.commit()
        
        # Calculate stats
        total_clients = db.query(Client).filter(Client.assigned_employee_id == current_user.id).count()
        total_visits = db.query(SiteVisit).filter(SiteVisit.employee_id == current_user.id).count()
        total_quotes = db.query(SiteVisit).filter(SiteVisit.employee_id == current_user.id).with_entities(SiteVisit.quotation_amount).all()
        total_quotes_sum = sum([q[0] for q in total_quotes]) if total_quotes else 0
        
        stats = {
            "total_clients": total_clients,
            "total_visits": total_visits,
            "total_quotes": total_quotes_sum
        }
        
        return templates.TemplateResponse("settings.html", {
            "request": request,
            "current_user": current_user,
            "stats": stats,
            "success": "Password changed successfully!"
        })
    except Exception as e:
        # Calculate stats for error case
        total_clients = db.query(Client).filter(Client.assigned_employee_id == current_user.id).count()
        total_visits = db.query(SiteVisit).filter(SiteVisit.employee_id == current_user.id).count()
        total_quotes = db.query(SiteVisit).filter(SiteVisit.employee_id == current_user.id).with_entities(SiteVisit.quotation_amount).all()
        total_quotes_sum = sum([q[0] for q in total_quotes]) if total_quotes else 0
        
        stats = {
            "total_clients": total_clients,
            "total_visits": total_visits,
            "total_quotes": total_quotes_sum
        }
        
        return templates.TemplateResponse("settings.html", {
            "request": request,
            "current_user": current_user,
            "stats": stats,
            "error": str(e)
        })

# Schedule Site Visit Route
@app.get("/site-visits/new", response_class=HTMLResponse)
async def schedule_site_visit(request: Request, current_user: User = Depends(get_current_user_from_cookie), db: Session = Depends(get_db)):
    # Get user's clients
    clients = db.query(Client).filter(Client.assigned_employee_id == current_user.id).all()
    
    # Get recent site visits
    recent_visits = db.query(SiteVisit).filter(SiteVisit.employee_id == current_user.id).order_by(SiteVisit.visit_date.desc()).limit(5).all()
    
    return templates.TemplateResponse("schedule_visit.html", {
        "request": request,
        "clients": clients,
        "recent_visits": recent_visits
    })

# Reports Route
@app.get("/reports", response_class=HTMLResponse)
async def reports_page(request: Request, current_user: User = Depends(get_current_user_from_cookie), db: Session = Depends(get_db)):
    from sqlalchemy import func, extract
    import json
    
    # Calculate comprehensive stats
    total_clients = db.query(Client).filter(Client.assigned_employee_id == current_user.id).count()
    total_visits = db.query(SiteVisit).filter(SiteVisit.employee_id == current_user.id).count()
    
    # New clients this month
    current_month = datetime.utcnow().replace(day=1)
    new_clients_this_month = db.query(Client).filter(
        Client.assigned_employee_id == current_user.id,
        Client.created_at >= current_month
    ).count()
    
    # Visits this month
    visits_this_month = db.query(SiteVisit).filter(
        SiteVisit.employee_id == current_user.id,
        SiteVisit.visit_date >= current_month
    ).count()
    
    # System size and quotation stats
    visit_stats = db.query(
        func.sum(SiteVisit.system_size).label('total_kw'),
        func.avg(SiteVisit.system_size).label('avg_system_size'),
        func.sum(SiteVisit.quotation_amount).label('total_quotes'),
        func.avg(SiteVisit.quotation_amount).label('avg_quotation')
    ).filter(SiteVisit.employee_id == current_user.id).first()
    
    total_kw = round(visit_stats.total_kw or 0, 1)
    avg_system_size = round(visit_stats.avg_system_size or 0, 1)
    total_quotes = visit_stats.total_quotes or 0
    avg_quotation = visit_stats.avg_quotation or 0
    
    # Monthly data for charts (last 6 months)
    monthly_data = db.query(
        extract('month', SiteVisit.visit_date).label('month'),
        func.count(SiteVisit.id).label('visit_count'),
        func.sum(SiteVisit.quotation_amount).label('total_amount')
    ).filter(
        SiteVisit.employee_id == current_user.id,
        SiteVisit.visit_date >= datetime.utcnow() - timedelta(days=180)
    ).group_by(extract('month', SiteVisit.visit_date)).all()
    
    # Property type distribution
    property_data = db.query(
        SiteVisit.property_type,
        func.count(SiteVisit.id).label('count')
    ).filter(SiteVisit.employee_id == current_user.id).group_by(SiteVisit.property_type).all()
    
    # Top clients by total quotation value
    top_clients_query = db.query(
        Client.id,
        Client.name,
        func.count(SiteVisit.id).label('total_visits'),
        func.sum(SiteVisit.quotation_amount).label('total_value'),
        func.sum(SiteVisit.system_size).label('total_kw')
    ).join(SiteVisit).filter(
        Client.assigned_employee_id == current_user.id
    ).group_by(Client.id, Client.name).order_by(func.sum(SiteVisit.quotation_amount).desc()).limit(5).all()
    
    # Recent visits
    recent_visits = db.query(SiteVisit).filter(SiteVisit.employee_id == current_user.id).order_by(SiteVisit.visit_date.desc()).limit(10).all()
    
    # Prepare chart data
    month_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
    monthly_labels = [month_names[int(m.month)-1] for m in monthly_data]
    monthly_visits = [m.visit_count for m in monthly_data]
    monthly_quotations = [round((m.total_amount or 0) / 1000, 1) for m in monthly_data]  # Convert to thousands
    
    property_labels = [p.property_type.replace('_', ' ').title() for p in property_data]
    property_counts = [p.count for p in property_data]
    
    # Format top clients
    top_clients = [{
        'name': client.name,
        'total_visits': client.total_visits,
        'total_value': client.total_value,
        'total_kw': round(client.total_kw, 1)
    } for client in top_clients_query]
    
    stats = {
        'total_clients': total_clients,
        'total_visits': total_visits,
        'new_clients_this_month': new_clients_this_month,
        'visits_this_month': visits_this_month,
        'total_kw': total_kw,
        'avg_system_size': avg_system_size,
        'total_quotes': total_quotes,
        'avg_quotation': avg_quotation
    }
    
    return templates.TemplateResponse("reports.html", {
        "request": request,
        "stats": stats,
        "top_clients": top_clients,
        "recent_visits": recent_visits,
        "monthly_labels": json.dumps(monthly_labels),
        "monthly_visits": json.dumps(monthly_visits),
        "monthly_quotations": json.dumps(monthly_quotations),
        "property_labels": json.dumps(property_labels),
        "property_data": json.dumps(property_counts)
    })

@app.get("/logout")
async def logout():
    response = RedirectResponse(url="/", status_code=303)
    response.delete_cookie(key="access_token")
    return response

# Export endpoints
@app.get("/reports/export/pdf")
async def export_reports_pdf(current_user: User = Depends(get_current_user_from_cookie), 
                            db: Session = Depends(get_db)):
    """Export reports as PDF"""
    
    # Get user's data
    clients = db.query(Client).filter(Client.assigned_employee_id == current_user.id).all()
    site_visits = db.query(SiteVisit).filter(SiteVisit.employee_id == current_user.id).all()
    
    # Create PDF buffer
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    story = []
    
    # Title
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        spaceAfter=30,
        textColor=colors.HexColor('#1f2937')
    )
    story.append(Paragraph("Voltmatic Energy Solutions - Reports", title_style))
    story.append(Paragraph(f"Employee: {current_user.full_name}", styles['Heading2']))
    story.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}", styles['Normal']))
    story.append(Spacer(1, 20))
    
    # Summary statistics
    total_clients = len(clients)
    total_visits = len(site_visits)
    total_quotations = sum(visit.quotation_amount for visit in site_visits)
    total_kw = sum(visit.system_size for visit in site_visits)
    
    summary_data = [
        ['Metric', 'Value'],
        ['Total Clients', str(total_clients)],
        ['Total Site Visits', str(total_visits)],
        ['Total Quotations (KSh)', f"{total_quotations:,.0f}"],
        ['Total System Size (kW)', f"{total_kw:.1f}"]
    ]
    
    summary_table = Table(summary_data, colWidths=[3*inch, 2*inch])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3b82f6')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    
    story.append(Paragraph("Summary Statistics", styles['Heading2']))
    story.append(summary_table)
    story.append(Spacer(1, 20))
    
    # Recent site visits
    if site_visits:
        story.append(Paragraph("Recent Site Visits", styles['Heading2']))
        visits_data = [['Date', 'Client', 'Property Type', 'System Size (kW)', 'Quotation (KSh)']]
        
        for visit in site_visits[-10:]:  # Last 10 visits
            client_name = next((c.name for c in clients if c.id == visit.client_id), "Unknown")
            visits_data.append([
                visit.visit_date.strftime('%Y-%m-%d'),
                client_name,
                visit.property_type,
                f"{visit.system_size:.1f}",
                f"{visit.quotation_amount:,.0f}"
            ])
        
        visits_table = Table(visits_data, colWidths=[1.2*inch, 1.5*inch, 1.2*inch, 1*inch, 1.1*inch])
        visits_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3b82f6')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('FONTSIZE', (0, 1), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        
        story.append(visits_table)
    
    # Build PDF
    doc.build(story)
    buffer.seek(0)
    
    return Response(
        content=buffer.getvalue(),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=voltmatic_reports_{current_user.id}_{datetime.now().strftime('%Y%m%d')}.pdf"}
    )

@app.get("/reports/export/excel")
async def export_reports_excel(current_user: User = Depends(get_current_user_from_cookie), 
                              db: Session = Depends(get_db)):
    """Export reports as Excel"""
    
    # Get user's data
    clients = db.query(Client).filter(Client.assigned_employee_id == current_user.id).all()
    site_visits = db.query(SiteVisit).filter(SiteVisit.employee_id == current_user.id).all()
    
    # Create workbook
    wb = Workbook()
    
    # Summary sheet
    ws_summary = wb.active
    ws_summary.title = "Summary"
    
    # Header styling
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="3B82F6", end_color="3B82F6", fill_type="solid")
    center_align = Alignment(horizontal="center", vertical="center")
    
    # Summary data
    ws_summary['A1'] = "Voltmatic Energy Solutions - Reports"
    ws_summary['A1'].font = Font(bold=True, size=16)
    ws_summary['A2'] = f"Employee: {current_user.full_name}"
    ws_summary['A3'] = f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    
    # Statistics
    ws_summary['A5'] = "Metric"
    ws_summary['B5'] = "Value"
    ws_summary['A5'].font = header_font
    ws_summary['A5'].fill = header_fill
    ws_summary['B5'].font = header_font
    ws_summary['B5'].fill = header_fill
    
    total_clients = len(clients)
    total_visits = len(site_visits)
    total_quotations = sum(visit.quotation_amount for visit in site_visits)
    total_kw = sum(visit.system_size for visit in site_visits)
    
    stats = [
        ("Total Clients", total_clients),
        ("Total Site Visits", total_visits),
        ("Total Quotations (KSh)", f"{total_quotations:,.0f}"),
        ("Total System Size (kW)", f"{total_kw:.1f}")
    ]
    
    for i, (metric, value) in enumerate(stats, 6):
        ws_summary[f'A{i}'] = metric
        ws_summary[f'B{i}'] = value
    
    # Clients sheet
    ws_clients = wb.create_sheet("Clients")
    client_headers = ["ID", "Name", "Phone", "Email", "Address", "Created Date"]
    
    for i, header in enumerate(client_headers, 1):
        cell = ws_clients.cell(row=1, column=i, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align
    
    for row, client in enumerate(clients, 2):
        ws_clients.cell(row=row, column=1, value=client.id)
        ws_clients.cell(row=row, column=2, value=client.name)
        ws_clients.cell(row=row, column=3, value=client.phone)
        ws_clients.cell(row=row, column=4, value=client.email or "")
        ws_clients.cell(row=row, column=5, value=client.address or "")
        ws_clients.cell(row=row, column=6, value=client.created_at.strftime('%Y-%m-%d'))
    
    # Site visits sheet
    ws_visits = wb.create_sheet("Site Visits")
    visit_headers = ["ID", "Client", "Visit Date", "Property Type", "Bedrooms", "Monthly Bill", 
                    "System Size (kW)", "Quotation (KSh)", "Budget Range", "Notes"]
    
    for i, header in enumerate(visit_headers, 1):
        cell = ws_visits.cell(row=1, column=i, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center_align
    
    for row, visit in enumerate(site_visits, 2):
        client_name = next((c.name for c in clients if c.id == visit.client_id), "Unknown")
        ws_visits.cell(row=row, column=1, value=visit.id)
        ws_visits.cell(row=row, column=2, value=client_name)
        ws_visits.cell(row=row, column=3, value=visit.visit_date.strftime('%Y-%m-%d'))
        ws_visits.cell(row=row, column=4, value=visit.property_type)
        ws_visits.cell(row=row, column=5, value=visit.bedrooms)
        ws_visits.cell(row=row, column=6, value=visit.monthly_bill)
        ws_visits.cell(row=row, column=7, value=visit.system_size)
        ws_visits.cell(row=row, column=8, value=visit.quotation_amount)
        ws_visits.cell(row=row, column=9, value=visit.budget_range)
        ws_visits.cell(row=row, column=10, value=visit.notes or "")
    
    # Auto-adjust column widths
    for ws in [ws_summary, ws_clients, ws_visits]:
        for column in ws.columns:
            max_length = 0
            column_letter = column[0].column_letter
            for cell in column:
                try:
                    if len(str(cell.value)) > max_length:
                        max_length = len(str(cell.value))
                except:
                    pass
            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[column_letter].width = adjusted_width
    
    # Save to buffer
    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    
    return Response(
        content=buffer.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=voltmatic_reports_{current_user.id}_{datetime.now().strftime('%Y%m%d')}.xlsx"}
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
