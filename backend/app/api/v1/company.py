import os
import uuid
import csv
import io
import json
from datetime import datetime
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Query, Form
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.core.deps import get_current_user, get_tenant_company_id, require_role, require_company_admin, require_permission, require_branding_admin
from app.core.permissions import user_has_permission
from app.core.security import get_password_hash, validate_password_strength
from app.core.config import settings
from app.services.event_bus import publish_realtime_event
from app.models.models import (
    Company, CompanySettings, User, Employee, Complaint, 
    InternalCommitteeMember, Subscription, SubscriptionPlan, AuditLog,
    CompanyAPIKey, Webinar, ClientServiceRequest
)
from app.schemas.schemas import (
    CompanyOut, CompanyUpdate, CompanyBrandingOut, CompanyBrandingUpdate,
    UserOut, UserCreate, UserUpdate,
    ComplaintOut, ComplaintCreate, ComplaintUpdate,
    ICMemberOut, ICMemberCreate, ICMemberUpdate,
    serialize_utc_dt
)
from app.services.pdf_service import PoSHReportPDFService

router = APIRouter()

ALLOWED_IMAGE_TYPES = {"image/png", "image/jpeg", "image/jpg", "image/svg+xml", "image/webp"}
MAX_IMAGE_SIZE = 5 * 1024 * 1024 # 5 MB

# ==========================================
# 1. COMPANY PROFILE
# ==========================================

@router.get("/profile", response_model=CompanyOut)
def get_company_profile(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    tenant_id = get_tenant_company_id(None, current_user, db)
    comp = db.query(Company).filter(Company.id == tenant_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Company not found")

    emp_count = db.query(Employee).filter(Employee.company_id == tenant_id).count()
    usr_count = db.query(User).filter(User.company_id == tenant_id).count()
    plan_name = comp.plan.display_name if comp.plan else "Enterprise Tier"

    return CompanyOut(
        id=comp.id,
        name=comp.name,
        slug=comp.slug,
        logo_url=comp.logo_url,
        favicon_url=comp.favicon_url,
        description=comp.description,
        contact_email=comp.contact_email,
        contact_number=comp.contact_number,
        is_active=comp.is_active,
        status=comp.status or "ACTIVE",
        primary_color=comp.primary_color or "#2A62FF",
        secondary_color=comp.secondary_color or "#1D4ED8",
        accent_color=comp.accent_color or "#F59E0B",
        sidebar_color=comp.sidebar_color or "#061122",
        welcome_message=comp.welcome_message,
        posh_reporting_url=comp.posh_reporting_url,
        posh_reporting_email=comp.posh_reporting_email,
        ic_chairperson=comp.ic_chairperson,
        industry=comp.industry,
        headquarters=comp.headquarters,
        subscription_plan_id=comp.subscription_plan_id,
        subscription_plan_name=plan_name,
        subscription_status=comp.subscription_status or "ACTIVE",
        total_employees=emp_count,
        total_users=usr_count,
        created_at=comp.created_at,
        updated_at=comp.updated_at
    )

@router.put("/profile", response_model=CompanyOut)
def update_company_profile(
    payload: CompanyUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_company_admin)
):
    tenant_id = get_tenant_company_id(None, current_user, db)
    comp = db.query(Company).filter(Company.id == tenant_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Company not found")

    if payload.name: comp.name = payload.name
    if payload.description is not None: comp.description = payload.description
    if payload.contact_email is not None: comp.contact_email = payload.contact_email
    if payload.contact_number is not None: comp.contact_number = payload.contact_number
    if payload.industry: comp.industry = payload.industry
    if payload.headquarters: comp.headquarters = payload.headquarters
    if payload.posh_reporting_url: comp.posh_reporting_url = payload.posh_reporting_url
    if payload.posh_reporting_email: comp.posh_reporting_email = payload.posh_reporting_email
    if payload.ic_chairperson: comp.ic_chairperson = payload.ic_chairperson

    audit = AuditLog(
        company_id=tenant_id,
        actor_user_id=current_user.id,
        user_email=current_user.email,
        action="COMPANY_PROFILE_UPDATED",
        details=f"Updated company profile by {current_user.email}"
    )
    db.add(audit)
    db.commit()
    db.refresh(comp)
    return get_company_profile(db, current_user)

# ==========================================
# 2. DYNAMIC BRANDING & LOGO UPLOAD
# ==========================================

@router.get("/branding", response_model=CompanyBrandingOut)
def get_company_branding(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    tenant_id = get_tenant_company_id(None, current_user, db)
    comp = db.query(Company).filter(Company.id == tenant_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Company not found")

    return CompanyBrandingOut(
        company_id=comp.id,
        company_name=comp.name,
        logo_url=comp.logo_url,
        favicon_url=comp.favicon_url,
        primary_color=comp.primary_color or "#2A62FF",
        secondary_color=comp.secondary_color or "#1D4ED8",
        accent_color=comp.accent_color or "#F59E0B",
        sidebar_color=comp.sidebar_color or "#061122",
        welcome_message=comp.welcome_message or f"Welcome to {comp.name} PoSH Portal"
    )

@router.put("/branding", response_model=CompanyBrandingOut)
def update_company_branding(
    payload: CompanyBrandingUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_branding_admin)
):
    tenant_id = get_tenant_company_id(None, current_user, db)
    comp = db.query(Company).filter(Company.id == tenant_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Company not found")

    if payload.primary_color: comp.primary_color = payload.primary_color
    if payload.secondary_color: comp.secondary_color = payload.secondary_color
    if payload.accent_color: comp.accent_color = payload.accent_color
    if payload.sidebar_color: comp.sidebar_color = payload.sidebar_color
    if payload.welcome_message is not None: comp.welcome_message = payload.welcome_message
    if payload.logo_url: comp.logo_url = payload.logo_url
    if payload.favicon_url: comp.favicon_url = payload.favicon_url

    audit = AuditLog(
        company_id=tenant_id,
        actor_user_id=current_user.id,
        user_email=current_user.email,
        action="BRANDING_THEME_UPDATED",
        details=f"Updated colors (P: {comp.primary_color}, S: {comp.secondary_color}, SB: {comp.sidebar_color})"
    )
    db.add(audit)
    db.commit()
    db.refresh(comp)

    return get_company_branding(db, current_user)

@router.post("/branding/logo")
async def upload_branding_logo(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_branding_admin)
):
    tenant_id = get_tenant_company_id(None, current_user, db)
    comp = db.query(Company).filter(Company.id == tenant_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Company not found")

    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid image type '{file.content_type}'. Allowed: PNG, JPEG, SVG, WebP."
        )

    content = await file.read()
    if len(content) > MAX_IMAGE_SIZE:
        raise HTTPException(status_code=400, detail="File exceeds maximum size of 5MB")

    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    ext = file.filename.split(".")[-1] if "." in file.filename else "png"
    clean_ext = ext.lower() if ext.lower() in ["png", "jpg", "jpeg", "svg", "webp"] else "png"
    if clean_ext == "svg" or file.content_type == "image/svg+xml":
        svg_text = content.decode("utf-8", errors="ignore").lower()
        if "<script" in svg_text or "javascript:" in svg_text or "onload=" in svg_text or "onerror=" in svg_text:
            raise HTTPException(status_code=400, detail="Unsafe SVG rejected: scripts and inline event handlers are prohibited.")
    filename = f"brand_{comp.slug}_{uuid.uuid4().hex[:8]}.{clean_ext}"
    filepath = os.path.join(settings.UPLOAD_DIR, filename)

    with open(filepath, "wb") as f:
        f.write(content)

    logo_url = f"/static/uploads/{filename}"
    comp.logo_url = logo_url

    audit = AuditLog(
        company_id=tenant_id,
        actor_user_id=current_user.id,
        user_email=current_user.email,
        action="BRAND_LOGO_UPLOADED",
        details=f"Uploaded new corporate brand logo: {filename}"
    )
    db.add(audit)
    db.commit()

    return {"status": "success", "logo_url": logo_url, "company_id": tenant_id}

# ==========================================
# 3. COMPANY USER MANAGEMENT
# ==========================================

@router.get("/users", response_model=List[UserOut])
def list_company_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_company_admin)
):
    tenant_id = get_tenant_company_id(None, current_user, db)
    users = db.query(User).filter(User.company_id == tenant_id).order_by(User.created_at.desc()).all()
    comp = db.query(Company).filter(Company.id == tenant_id).first()
    comp_name = comp.name if comp else ""

    return [
        UserOut(
            id=u.id,
            email=u.email,
            full_name=u.full_name,
            role=u.role,
            company_id=u.company_id,
            company_name=comp_name,
            designation=u.designation or "Member",
            phone=u.phone,
            is_active=u.is_active,
            status=u.status or "ACTIVE",
            created_at=u.created_at,
            last_login_at=u.last_login_at
        ) for u in users
    ]

@router.post("/users", response_model=UserOut)
def create_company_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_company_admin)
):
    tenant_id = get_tenant_company_id(None, current_user, db)
    
    # Restrict company admin from creating Super Admins or Partner Admins
    if payload.role in ["SUPER_ADMIN", "PLATFORM_ADMIN", "PARTNER_ADMIN", "MIDDLEMAN_ADMIN"]:
        raise HTTPException(
            status_code=403,
            detail="Company administrators cannot create Super Admin or Partner Admin accounts"
        )

    # Enforce password strength
    pw_err = validate_password_strength(payload.password)
    if pw_err:
        raise HTTPException(status_code=400, detail=f"Weak password: {pw_err}")

    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="User with this email already exists")

    new_user = User(
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=get_password_hash(payload.password),
        role=payload.role or "HR_MANAGER",
        company_id=tenant_id,
        designation=payload.designation or "Corporate Member",
        phone=payload.phone,
        is_active=True,
        status="ACTIVE"
    )
    db.add(new_user)

    audit = AuditLog(
        company_id=tenant_id,
        actor_user_id=current_user.id,
        user_email=current_user.email,
        action="COMPANY_USER_CREATED",
        details=f"Created user {new_user.email} with role {new_user.role}"
    )
    db.add(audit)
    db.commit()
    db.refresh(new_user)

    comp = db.query(Company).filter(Company.id == tenant_id).first()
    return UserOut(
        id=new_user.id,
        email=new_user.email,
        full_name=new_user.full_name,
        role=new_user.role,
        company_id=new_user.company_id,
        company_name=comp.name if comp else "",
        designation=new_user.designation,
        phone=new_user.phone,
        is_active=new_user.is_active,
        status=new_user.status,
        created_at=new_user.created_at,
        last_login_at=new_user.last_login_at
    )

@router.delete("/users/{user_id}")
def delete_company_user(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_company_admin)
):
    tenant_id = get_tenant_company_id(None, current_user, db)
    user = db.query(User).filter(User.id == user_id, User.company_id == tenant_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found in this company")

    if user.id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot delete your own account")

    email = user.email
    db.delete(user)
    
    audit = AuditLog(
        company_id=tenant_id,
        actor_user_id=current_user.id,
        user_email=current_user.email,
        action="COMPANY_USER_DELETED",
        details=f"Removed user {email} from company roster"
    )
    db.add(audit)
    db.commit()

    return {"status": "success", "message": f"User {email} removed."}

# ==========================================
# 4. POSH STATUTORY COMPLAINTS MANAGEMENT
# ==========================================

@router.get("/complaints", response_model=List[ComplaintOut])
def list_company_complaints(
    status_filter: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("ic.grievances.read"))
):
    tenant_id = get_tenant_company_id(None, current_user, db)
    query = db.query(Complaint).filter(Complaint.company_id == tenant_id)

    if status_filter and status_filter != "ALL":
        query = query.filter(Complaint.status == status_filter)

    complaints = query.order_by(Complaint.filing_date.desc()).all()
    return complaints

@router.post("/complaints", response_model=ComplaintOut)
def file_posh_complaint(
    payload: ComplaintCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role(["SUPER_ADMIN", "PLATFORM_ADMIN", "COMPANY_ADMIN", "HR_ADMIN", "IC_MEMBER"]))
):
    tenant_id = get_tenant_company_id(None, current_user, db)
    comp = db.query(Company).filter(Company.id == tenant_id).first()
    
    # Generate unique complaint tracking number
    year = datetime.utcnow().year
    count = db.query(Complaint).filter(Complaint.company_id == tenant_id).count() + 1
    slug_prefix = (comp.slug.upper()[:4] if comp else "COMP")
    complaint_no = f"POSH-{slug_prefix}-{year}-{count:03d}"

    complaint = Complaint(
        company_id=tenant_id,
        complaint_number=complaint_no,
        incident_date=payload.incident_date or datetime.utcnow(),
        complainant_name=payload.complainant_name,
        complainant_department=payload.complainant_department or "General",
        complainant_email=payload.complainant_email,
        respondent_name=payload.respondent_name,
        respondent_department=payload.respondent_department or "General",
        summary=payload.summary,
        assigned_ic_chair=payload.assigned_ic_chair or comp.ic_chairperson,
        confidentiality_level=payload.confidentiality_level or "STRICT_IC_CONFIDENTIAL",
        status="FILED"
    )
    db.add(complaint)

    # Note: We deliberately DO NOT log the sensitive complaint summary or complainant name in general audit logs!
    audit = AuditLog(
        company_id=tenant_id,
        actor_user_id=current_user.id,
        user_email=current_user.email,
        action="POSH_COMPLAINT_REGISTERED",
        details=f"Statutory grievance {complaint_no} recorded under confidential IC charter"
    )
    db.add(audit)
    db.commit()
    db.refresh(complaint)
    return complaint

@router.get("/complaints/{complaint_id}", response_model=ComplaintOut)
def get_complaint_details(
    complaint_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("ic.grievances.read"))
):
    tenant_id = get_tenant_company_id(None, current_user, db)
    complaint = db.query(Complaint).filter(
        Complaint.id == complaint_id,
        Complaint.company_id == tenant_id
    ).first()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint record not found")
    return complaint

@router.put("/complaints/{complaint_id}", response_model=ComplaintOut)
def update_complaint_status(
    complaint_id: str,
    payload: ComplaintUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("ic.grievances.update"))
):
    tenant_id = get_tenant_company_id(None, current_user, db)
    complaint = db.query(Complaint).filter(
        Complaint.id == complaint_id,
        Complaint.company_id == tenant_id
    ).first()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint record not found")

    if payload.status:
        complaint.status = payload.status
        if payload.status in ["REPORT_SUBMITTED", "ACTION_TAKEN", "CLOSED"] and not complaint.resolution_date:
            complaint.resolution_date = datetime.utcnow()
    if payload.action_taken is not None:
        complaint.action_taken = payload.action_taken
    if payload.assigned_ic_chair:
        complaint.assigned_ic_chair = payload.assigned_ic_chair
    if payload.target_resolution_date:
        complaint.target_resolution_date = payload.target_resolution_date
    if payload.summary:
        complaint.summary = payload.summary

    audit = AuditLog(
        company_id=tenant_id,
        actor_user_id=current_user.id,
        user_email=current_user.email,
        action="POSH_COMPLAINT_STAGE_UPDATED",
        details=f"Updated status for grievance {complaint.complaint_number} to '{complaint.status}'"
    )
    db.add(audit)
    db.commit()
    db.refresh(complaint)
    return complaint

# ==========================================
# 5. INTERNAL COMMITTEE (IC) CONSTITUTION
# ==========================================

@router.get("/ic-members", response_model=List[ICMemberOut])
def list_ic_members(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    tenant_id = get_tenant_company_id(None, current_user, db)
    return db.query(InternalCommitteeMember).filter(
        InternalCommitteeMember.company_id == tenant_id
    ).order_by(InternalCommitteeMember.appointed_date.asc()).all()

@router.post("/ic-members", response_model=ICMemberOut)
def add_ic_member(
    payload: ICMemberCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_company_admin)
):
    tenant_id = get_tenant_company_id(None, current_user, db)

    member = InternalCommitteeMember(
        company_id=tenant_id,
        name=payload.name,
        email=payload.email,
        role_in_committee=payload.role_in_committee,
        designation=payload.designation or "Committee Member",
        phone=payload.phone,
        is_external=payload.is_external,
        appointed_date=payload.appointed_date or datetime.utcnow(),
        term_expiry_date=payload.term_expiry_date
    )
    db.add(member)

    audit = AuditLog(
        company_id=tenant_id,
        actor_user_id=current_user.id,
        user_email=current_user.email,
        action="IC_CONSTITUTION_UPDATED",
        details=f"Added IC member '{member.name}' ({member.role_in_committee})"
    )
    db.add(audit)
    db.commit()
    db.refresh(member)
    return member

@router.delete("/ic-members/{member_id}")
def delete_ic_member(
    member_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_company_admin)
):
    tenant_id = get_tenant_company_id(None, current_user, db)
    member = db.query(InternalCommitteeMember).filter(
        InternalCommitteeMember.id == member_id,
        InternalCommitteeMember.company_id == tenant_id
    ).first()
    if not member:
        raise HTTPException(status_code=404, detail="IC Member not found")

    name = member.name
    db.delete(member)

    audit = AuditLog(
        company_id=tenant_id,
        actor_user_id=current_user.id,
        user_email=current_user.email,
        action="IC_MEMBER_REMOVED",
        details=f"Removed IC member '{name}'"
    )
    db.add(audit)
    db.commit()
    return {"status": "success", "message": f"IC Member '{name}' removed."}

# ==========================================
# 6. SUBSCRIPTION & USAGE LIMITS
# ==========================================

@router.get("/subscription")
def get_company_subscription_details(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    tenant_id = get_tenant_company_id(None, current_user, db)
    comp = db.query(Company).filter(Company.id == tenant_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Company not found")

    plan = comp.plan
    emp_count = db.query(Employee).filter(Employee.company_id == tenant_id).count()
    max_employees = plan.max_employees if plan else 2000
    plan_name = plan.display_name if plan else "Enterprise Tier"

    usage_pct = round((emp_count / max_employees) * 100, 1) if max_employees > 0 else 0.0

    return {
        "company_id": comp.id,
        "company_name": comp.name,
        "plan_name": plan_name,
        "plan_status": comp.subscription_status or "ACTIVE",
        "current_employees": emp_count,
        "max_employees": max_employees,
        "usage_percentage": min(usage_pct, 100.0),
        "limit_reached": (emp_count >= max_employees) if max_employees > 0 else False,
        "features": plan.features if plan else "[]"
    }

# ==========================================
# 7. ANNUAL STATUTORY REPORT (PDF EXPORT)
# ==========================================

@router.get("/reports/annual-statutory-pdf")
def download_annual_statutory_pdf(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("company.reports.export"))
):
    """
    Generates and downloads the official POSH Section 21 Annual Statutory Compliance PDF.
    Contains IC constitution, complaints ledger, training KPIs, and certification summary.
    """
    tenant_id = get_tenant_company_id(None, current_user, db)
    comp = db.query(Company).filter(Company.id == tenant_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Company not found")

    # Fetch tenant metrics
    total_emp = db.query(Employee).filter(Employee.company_id == tenant_id).count()
    trained_emp = db.query(Employee).filter(Employee.company_id == tenant_id, Employee.training_status == "COMPLETED").count()
    training_pct = round((trained_emp / total_emp) * 100, 1) if total_emp > 0 else 0.0
    passed_assessments = db.query(Employee).filter(Employee.company_id == tenant_id, Employee.assessment_status == "PASSED").count()
    certificates_issued = db.query(Employee).filter(Employee.company_id == tenant_id, Employee.certificate_status == "ISSUED").count()

    ic_members_rows = db.query(InternalCommitteeMember).filter(
        InternalCommitteeMember.company_id == tenant_id
    ).all()

    ic_members = [
        {
            "name": m.name,
            "role_in_committee": m.role_in_committee or "IC Member",
            "designation": m.designation or "Corporate Member",
            "is_external": m.is_external
        }
        for m in ic_members_rows
    ]

    ic_chair_name = "Not Formally Appointed"
    for m in ic_members_rows:
        role_lower = (m.role_in_committee or "").lower()
        if "presiding" in role_lower or "chair" in role_lower:
            ic_chair_name = m.name
            break

    can_view_grievances = user_has_permission(current_user, "ic.grievances.read", db)
    complaints_rows = db.query(Complaint).filter(Complaint.company_id == tenant_id).all()
    complaints = [
        {
            "complaint_number": c.complaint_number,
            "status": c.status,
            "is_anonymous": True if not can_view_grievances else (c.confidentiality_level == "STRICTLY_ANONYMOUS" or "Confidential" in (c.complainant_name or "")),
            "summary": (c.summary or "Confidential inquiry") if can_view_grievances else "Redacted (Confidential IC Access Required)",
            "action_taken": (c.action_taken or "Pending formal inquiry closure") if can_view_grievances else "Confidential Under Section 16",
            "filing_date": c.filing_date.isoformat() if c.filing_date else datetime.utcnow().isoformat()
        }
        for c in complaints_rows
    ]

    webinars_rows = db.query(Webinar).filter(Webinar.company_id == tenant_id).all()
    webinars = [
        {
            "title": w.title,
            "speaker": w.speaker,
            "session_time": w.session_time.strftime("%d-%b-%Y") if w.session_time else "N/A",
            "status": w.status,
            "attendees_count": w.attendees_count or 0
        }
        for w in webinars_rows
    ]

    pdf_buffer = PoSHReportPDFService.generate_annual_statutory_report(
        company_name=comp.name,
        company_slug=comp.slug,
        headquarters="Corporate Headquarters",
        industry="Enterprise Organization",
        ic_chair=ic_chair_name,
        mandate_year=str(datetime.utcnow().year),
        total_employees=total_emp,
        trained_employees=trained_emp,
        training_pct=training_pct,
        passed_assessments=passed_assessments,
        certificates_issued=certificates_issued,
        ic_members=ic_members,
        complaints=complaints,
        webinars=webinars
    )

    filename = f"POSH_Annual_Statutory_Report_{comp.slug}_{datetime.utcnow().year}.pdf"
    
    # Audit log entry for statutory report export
    audit = AuditLog(
        company_id=tenant_id,
        actor_user_id=current_user.id,
        user_email=current_user.email,
        action="STATUTORY_ANNUAL_REPORT_EXPORTED",
        details=f"Exported Section 21 Annual Report for calendar year {datetime.utcnow().year}"
    )
    db.add(audit)
    db.commit()

    return StreamingResponse(
        pdf_buffer,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename={filename}",
            "Access-Control-Expose-Headers": "Content-Disposition"
        }
    )

# ==========================================
# 8. LMS & WEBHOOK INTEGRATIONS
# ==========================================

@router.get("/integrations")
def get_company_integrations(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_company_admin)
):
    """
    Returns API keys, webhook endpoints, and sync status for external LMS connectors.
    """
    tenant_id = get_tenant_company_id(None, current_user, db)
    api_keys = db.query(CompanyAPIKey).filter(CompanyAPIKey.company_id == tenant_id).all()
    
    return {
        "company_id": tenant_id,
        "webhook_url": f"https://api.digiposh.cloud/api/v1/integrations/webhook/{tenant_id}",
        "lms_adapter": "Leap10x / Cornerstone / Workday REST Sync",
        "sync_frequency": "Real-time Webhook & Hourly Cron",
        "api_keys": [
            {
                "id": k.id,
                "name": k.name,
                "masked_key": k.masked_key,
                "created_at": serialize_utc_dt(k.created_at),
                "last_used_at": serialize_utc_dt(k.last_used_at),
                "is_active": k.is_active
            }
            for k in api_keys
        ]
    }

@router.post("/integrations/api-keys")
def generate_api_key(
    payload: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_company_admin)
):
    """
    Generates a secure hashed API key for LMS webhook ingestion.
    """
    tenant_id = get_tenant_company_id(None, current_user, db)
    name = payload.get("name", "Leap10x LMS Live Sync Key")
    
    raw_token = f"posh_live_{uuid.uuid4().hex}"
    masked = f"posh_live_...{raw_token[-6:]}"
    hashed = get_password_hash(raw_token)

    new_key = CompanyAPIKey(
        company_id=tenant_id,
        name=name,
        key_prefix="posh_live_",
        masked_key=masked,
        hashed_key=hashed,
        is_active=True
    )
    db.add(new_key)
    
    audit = AuditLog(
        company_id=tenant_id,
        actor_user_id=current_user.id,
        user_email=current_user.email,
        action="INTEGRATION_KEY_GENERATED",
        details=f"Generated new API Key '{name}'"
    )
    db.add(audit)
    db.commit()

    return {
        "status": "success",
        "id": new_key.id,
        "name": name,
        "api_key": raw_token,
        "masked_key": masked,
        "warning": "Copy this key now. For enterprise security, it will never be displayed in plaintext again."
    }


@router.delete("/integrations/api-keys/{key_id}")
def revoke_api_key(
    key_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_company_admin),
):
    """Revokes an existing company API key so external webhooks can no longer authenticate with it."""
    tenant_id = get_tenant_company_id(None, current_user, db)
    key_obj = db.query(CompanyAPIKey).filter(
        CompanyAPIKey.id == key_id,
        CompanyAPIKey.company_id == tenant_id,
    ).first()
    if not key_obj:
        raise HTTPException(status_code=404, detail="API key not found")

    key_obj.is_active = False
    db.add(AuditLog(
        company_id=tenant_id,
        actor_user_id=current_user.id,
        user_email=current_user.email,
        action="INTEGRATION_KEY_REVOKED",
        details=f"Revoked API Key '{key_obj.name}' ({key_obj.masked_key})",
    ))
    db.commit()
    return {"status": "success", "message": f"API key '{key_obj.name}' revoked."}

@router.post("/integrations/simulate-lms-sync")
def simulate_lms_sync(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_company_admin)
):
    """
    Simulates inbound webhook ingestion from Leap10x or Workday LMS,
    progressing employee modules and recalculating completion metrics.
    """
    tenant_id = get_tenant_company_id(None, current_user, db)
    
    # Touch or create an API key if not exists
    key = db.query(CompanyAPIKey).filter(CompanyAPIKey.company_id == tenant_id).first()
    if not key:
        raw_token = f"posh_live_{uuid.uuid4().hex}"
        key = CompanyAPIKey(
            company_id=tenant_id,
            name="Default Leap10x Ingestion Adapter",
            key_prefix="posh_live_",
            masked_key=f"posh_live_...{raw_token[-6:]}",
            hashed_key=get_password_hash(raw_token),
            is_active=True,
            last_used_at=datetime.utcnow()
        )
        db.add(key)
    else:
        key.last_used_at = datetime.utcnow()

    # Progress up to 15 pending employees
    employees = db.query(Employee).filter(Employee.company_id == tenant_id).all()
    synced_count = 0
    for emp in employees:
        if emp.training_status != "COMPLETED":
            emp.training_progress_pct = min(100.0, (emp.training_progress_pct or 0.0) + 25.0)
            if emp.training_progress_pct >= 100.0:
                emp.training_status = "COMPLETED"
                emp.training_completion_date = datetime.utcnow()
            synced_count += 1
            if synced_count >= 15:
                break

    audit = AuditLog(
        company_id=tenant_id,
        actor_user_id=current_user.id,
        user_email=current_user.email,
        action="LMS_WEBHOOK_SYNC_TRIGGERED",
        details=f"Processed external LMS batch payload. Updated {synced_count} employee records."
    )
    db.add(audit)
    db.commit()

    return {
        "status": "success",
        "synced_records": synced_count,
        "synced_at": datetime.utcnow().isoformat(),
        "source": "Leap10x LMS Enterprise Webhook Relay",
        "message": f"Successfully synchronized {synced_count} employee learning records from LMS pipeline."
    }


# ==========================================
# 6. EMPLOYEE CREDITS & QUOTA STATUS
# ==========================================

@router.get("/credits")
def get_company_credit_status(
    company_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Authoritative credit & capacity quota status for client companies."""
    tenant_id = get_tenant_company_id(company_id, current_user, db)
    comp = db.query(Company).filter(Company.id == tenant_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Company not found")

    total_quota = comp.assigned_seat_quota if comp.assigned_seat_quota is not None else 0
    used_credits = db.query(Employee).filter(Employee.company_id == tenant_id).count()
    remaining = max(0, total_quota - used_credits)
    is_exhausted = remaining <= 0
    is_near = (remaining <= 50) or ((used_credits / max(total_quota, 1)) >= 0.90)

    return {
        "company_id": comp.id,
        "company_name": comp.name,
        "credits_total": total_quota,
        "credits_used": used_credits,
        "credits_remaining": remaining,
        "is_exhausted": is_exhausted,
        "is_near_exhaustion": is_near,
        "utilization_pct": round((used_credits / max(total_quota, 1)) * 100, 1),
        "seat_price_inr": 200,
        "seat_price_usd": 2.50,
        "currency": settings.PAYMENT_CURRENCY
    }


# ==========================================
# 7. SERVICE REQUESTS (CSV ROSTER & CONCERNS)
# ==========================================

class EmployeeAdditionItem(BaseModel):
    name: str
    email: str
    phone: Optional[str] = None
    department: Optional[str] = "General"
    designation: Optional[str] = "Team Member"
    notes: Optional[str] = None

class EmployeeAdditionPayload(BaseModel):
    employees: List[EmployeeAdditionItem]
    notes: Optional[str] = None

class CorporateConcernPayload(BaseModel):
    title: str
    category: str = "GENERAL"
    priority: str = "NORMAL"
    description: str


class CreditApprovalRequestPayload(BaseModel):
    requested_credits: int
    message: str
    company_id: Optional[str] = None


@router.post("/credits/request")
def request_more_user_credits(
    payload: CreditApprovalRequestPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_company_admin)
):
    """
    Client notice/message to Super Admin requesting approval for additional user credits (seats).
    """
    if payload.requested_credits < 1 or payload.requested_credits > 100000:
        raise HTTPException(status_code=400, detail="Requested user credits must be between 1 and 100,000.")
    msg = (payload.message or "").strip()
    if not msg:
        raise HTTPException(status_code=400, detail="Please include a short notice/message for the Super Admin.")

    tenant_id = get_tenant_company_id(payload.company_id, current_user, db)
    comp = db.query(Company).filter(Company.id == tenant_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Company not found")

    used = db.query(Employee).filter(Employee.company_id == tenant_id).count()
    quota = comp.assigned_seat_quota if comp.assigned_seat_quota is not None else 0

    service_req = ClientServiceRequest(
        company_id=tenant_id,
        submitted_by_user_id=current_user.id,
        request_type="CREDIT_APPROVAL_REQUEST",
        title=f"User Credit Approval Request (+{payload.requested_credits} Users)",
        description=msg,
        category="BILLING",
        priority="HIGH",
        row_count=payload.requested_credits,
        status="PENDING",
        payload_json=json.dumps({
            "requested_credits": payload.requested_credits,
            "current_quota": quota,
            "current_used": used,
            "requested_by": current_user.email,
        })
    )
    db.add(service_req)
    db.add(AuditLog(
        company_id=tenant_id,
        actor_user_id=current_user.id,
        user_email=current_user.email,
        action="CREDIT_APPROVAL_REQUESTED",
        details=f"Requested +{payload.requested_credits} additional user credits from Super Admin: {msg[:120]}"
    ))
    publish_realtime_event(
        db=db,
        event_type="CREDIT_APPROVAL_REQUESTED",
        title=f"Credit Approval Notice: {comp.name}",
        message=f"{comp.name} requested +{payload.requested_credits} user credits. Notice: {msg[:100]}",
        company_id=comp.id,
        user_id=current_user.id,
        payload={"request_id": service_req.id, "requested_credits": payload.requested_credits}
    )
    if comp.partner_id:
        publish_realtime_event(
            db=db,
            event_type="CREDIT_APPROVAL_REQUESTED",
            title=f"Client Credit Request: {comp.name}",
            message=f"{comp.name} requested +{payload.requested_credits} user credits. Notice: {msg[:100]}",
            company_id=comp.partner_id,
            user_id=current_user.id,
            payload={"request_id": service_req.id, "client_company_id": comp.id, "requested_credits": payload.requested_credits}
        )
    db.commit()
    db.refresh(service_req)

    return {
        "status": "success",
        "request_id": service_req.id,
        "requested_credits": payload.requested_credits,
        "message": f"Notice sent to Super Admin for +{payload.requested_credits} user credits. You will be notified once approved."
    }


@router.get("/service-requests")
def list_client_service_requests(
    company_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Lists requests submitted by this company (CSV uploads, employee adds, concerns)."""
    tenant_id = get_tenant_company_id(company_id, current_user, db)
    requests = db.query(ClientServiceRequest).filter(
        ClientServiceRequest.company_id == tenant_id
    ).order_by(ClientServiceRequest.created_at.desc()).limit(100).all()

    return [
        {
            "id": r.id,
            "company_id": r.company_id,
            "request_type": r.request_type,
            "title": r.title,
            "description": r.description,
            "category": r.category,
            "priority": r.priority,
            "file_url": r.file_url,
            "filename": r.filename,
            "row_count": r.row_count,
            "status": r.status,
            "admin_notes": r.admin_notes,
            "payload": json.loads(r.payload_json) if r.payload_json else None,
            "created_at": serialize_utc_dt(r.created_at),
            "updated_at": serialize_utc_dt(r.updated_at),
        }
        for r in requests
    ]


@router.post("/service-requests/upload-csv")
async def client_upload_csv_roster(
    file: UploadFile = File(...),
    notes: Optional[str] = Form(None),
    company_id: Optional[str] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_company_admin)
):
    """
    Client uploads employee CSV roster (names, emails, phones, department, designation).
    Calculates remaining credits, saves file for Super Admin access, and notifies Super Admin.
    """
    tenant_id = get_tenant_company_id(company_id, current_user, db)
    comp = db.query(Company).filter(Company.id == tenant_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Company not found")

    filename_clean = (file.filename or "").strip()
    if not filename_clean.lower().endswith((".csv", ".xlsx", ".xls")):
        raise HTTPException(status_code=400, detail="Unsupported roster format. Only .csv, .xlsx, and .xls files are allowed.")

    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Roster file exceeds maximum allowed size of 10MB.")
    try:
        text_content = content.decode("utf-8-sig")
    except Exception:
        text_content = content.decode("latin-1")

    reader = csv.DictReader(io.StringIO(text_content))
    rows = []
    for r in reader:
        clean_row = {k.strip().lower(): (v.strip() if v else "") for k, v in r.items() if k}
        name = clean_row.get("name") or f"{clean_row.get('first_name', '')} {clean_row.get('last_name', '')}".strip()
        email = clean_row.get("email") or clean_row.get("corporate_email") or ""
        phone = clean_row.get("phone") or clean_row.get("number") or clean_row.get("mobile") or clean_row.get("contact_number") or ""
        dept = clean_row.get("department") or "General"
        designation = clean_row.get("designation") or "Team Member"
        
        if email or name:
            rows.append({
                "name": name or email,
                "email": email,
                "phone": phone,
                "department": dept,
                "designation": designation
            })

    row_count = len(rows)
    if row_count == 0:
        raise HTTPException(status_code=400, detail="CSV file contains no valid employee rows.")

    used_credits = db.query(Employee).filter(Employee.company_id == tenant_id).count()
    quota = comp.assigned_seat_quota if comp.assigned_seat_quota is not None else 0
    remaining = max(0, quota - used_credits)
    exceeds_quota = row_count > remaining

    # Automatic Insufficient-Credit Gmail Alert (exclusively to CREDIT_ALERT_RECIPIENTS, deduplicated)
    if exceeds_quota:
        additional_needed = row_count - remaining
        dedup_key = f"credit_alert:{tenant_id}:{filename_clean}:{row_count}"
        if not distributed_cache.get(dedup_key):
            distributed_cache.set(dedup_key, True, ttl_seconds=300)
            alert_emails = [
                e.strip()
                for e in (settings.CREDIT_ALERT_RECIPIENTS or "tech@hryaar.com").split(",")
                if e.strip()
            ]
            if alert_emails:
                try:
                    from app.services.gmail_service import gmail_service
                    await gmail_service.send_bulk_emails(
                        recipients=[{"email": addr, "name": "HRYAAR Admin"} for addr in alert_emails],
                        subject=f"Insufficient Credits Alert: {comp.name} (+{additional_needed} credits needed)",
                        body_builder=lambda _r: (
                            f"Insufficient Credits CSV Upload Alert\n\n"
                            f"Company Name: {comp.name}\n"
                            f"Company ID: {comp.id}\n"
                            f"CSV Filename: {filename_clean}\n"
                            f"Employees in Uploaded CSV: {row_count}\n"
                            f"Available Credits Remaining: {remaining}\n"
                            f"Additional Credits Required: {additional_needed}\n\n"
                            f"No credits were deducted and no employees were partially imported."
                        ),
                    )
                except Exception:
                    # Gmail sending failures must never break CSV upload validation
                    pass

    # DPDP Act Sec 8(5): Store PII employee rosters in private non-public directory (never in public /static/uploads/)
    private_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "private_uploads")
    os.makedirs(private_dir, exist_ok=True)
    clean_filename = f"roster_{comp.slug}_{uuid.uuid4().hex[:8]}.csv"
    filepath = os.path.join(private_dir, clean_filename)
    with open(filepath, "wb") as f:
        f.write(content)

    file_url = f"/api/v1/company/service-requests/private-roster/{clean_filename}"

    service_req = ClientServiceRequest(
        company_id=tenant_id,
        submitted_by_user_id=current_user.id,
        request_type="CSV_ROSTER_UPLOAD",
        title=f"Employee Roster Import ({row_count} employees)",
        description=notes or f"Roster submitted by {current_user.full_name or current_user.email} with {row_count} employee records.",
        category="ENROLLMENT",
        priority="NORMAL" if not exceeds_quota else "HIGH",
        file_url=file_url,
        filename=file.filename,
        row_count=row_count,
        status="PENDING",
        payload_json=json.dumps({
            "total_rows": row_count,
            "preview": rows[:5],
            "remaining_credits": remaining,
            "exceeds_quota": exceeds_quota
        })
    )
    db.add(service_req)

    publish_realtime_event(
        db=db,
        event_type="CSV_ROSTER_SUBMITTED",
        title="Client CSV Roster Submitted",
        message=f"{comp.name} uploaded a roster containing {row_count} employees ({'Within quota' if not exceeds_quota else f'Requires +{row_count - remaining} seat credits'}).",
        company_id=comp.id,
        user_id=current_user.id,
        payload={
            "request_id": service_req.id,
            "filename": file.filename,
            "row_count": row_count,
            "file_url": file_url,
            "exceeds_quota": exceeds_quota
        }
    )

    db.commit()
    db.refresh(service_req)

    return {
        "status": "success",
        "request_id": service_req.id,
        "filename": file.filename,
        "row_count": row_count,
        "file_url": file_url,
        "remaining_credits": remaining,
        "exceeds_quota": exceeds_quota,
        "preview": rows[:5],
        "message": "CSV Roster successfully submitted for Super Admin review and enrollment."
    }


@router.post("/service-requests/employee-addition")
def client_request_employee_addition(
    payload: EmployeeAdditionPayload,
    company_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_company_admin)
):
    """Client submits individual or batch employee addition requests."""
    tenant_id = get_tenant_company_id(company_id, current_user, db)
    comp = db.query(Company).filter(Company.id == tenant_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Company not found")

    count = len(payload.employees)
    if count == 0:
        raise HTTPException(status_code=400, detail="Provide at least one employee to add.")

    used_credits = db.query(Employee).filter(Employee.company_id == tenant_id).count()
    quota = comp.assigned_seat_quota if comp.assigned_seat_quota is not None else 0
    remaining = max(0, quota - used_credits)

    service_req = ClientServiceRequest(
        company_id=tenant_id,
        submitted_by_user_id=current_user.id,
        request_type="EMPLOYEE_ADDITION",
        title=f"Request to add {count} employee(s)",
        description=payload.notes or f"Requested {count} employee enrollments for {comp.name}.",
        category="ENROLLMENT",
        priority="NORMAL",
        row_count=count,
        status="PENDING",
        payload_json=json.dumps({
            "employees": [e.model_dump() for e in payload.employees],
            "remaining_credits": remaining
        })
    )
    db.add(service_req)

    publish_realtime_event(
        db=db,
        event_type="EMPLOYEE_REQUEST_SUBMITTED",
        title="Employee Addition Request",
        message=f"{comp.name} requested onboarding of {count} employee(s).",
        company_id=comp.id,
        user_id=current_user.id,
        payload={"request_id": service_req.id, "count": count}
    )

    db.commit()
    db.refresh(service_req)

    return {
        "status": "success",
        "request_id": service_req.id,
        "count": count,
        "message": f"Successfully submitted request to add {count} employee(s)."
    }


@router.post("/service-requests/concern")
def client_submit_concern(
    payload: CorporateConcernPayload,
    company_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_company_admin)
):
    """Client submits operational concerns, inquiry assistance, or compliance requests to Super Admin."""
    tenant_id = get_tenant_company_id(company_id, current_user, db)
    comp = db.query(Company).filter(Company.id == tenant_id).first()
    if not comp:
        raise HTTPException(status_code=404, detail="Company not found")

    service_req = ClientServiceRequest(
        company_id=tenant_id,
        submitted_by_user_id=current_user.id,
        request_type="CORPORATE_CONCERN",
        title=payload.title,
        description=payload.description,
        category=payload.category,
        priority=payload.priority,
        status="PENDING",
        payload_json=json.dumps({"submitted_by": current_user.full_name or current_user.email})
    )
    db.add(service_req)

    publish_realtime_event(
        db=db,
        event_type="CLIENT_CONCERN_SUBMITTED",
        title=f"Client Concern: {payload.title}",
        message=f"[{payload.priority}] {comp.name}: {payload.description[:100]}...",
        company_id=comp.id,
        user_id=current_user.id,
        payload={"request_id": service_req.id, "category": payload.category, "priority": payload.priority}
    )

    db.commit()
    db.refresh(service_req)

    return {
        "status": "success",
        "request_id": service_req.id,
        "message": "Your request has been logged and transmitted to the Super Admin Operations Desk."
    }


@router.get("/dpdp/export-my-data")
def dpdp_export_personal_data(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    DPDP Act 2023 — Section 11 (Right to Access Information about Personal Data).
    Exports all personal data stored for the authenticated Data Principal.
    """
    emp = db.query(Employee).filter(
        func.lower(Employee.email) == current_user.email.strip().lower()
    ).first()
    db.add(AuditLog(
        company_id=current_user.company_id,
        actor_user_id=current_user.id,
        user_email=current_user.email,
        action="DPDP_DATA_EXPORT",
        details=f"Data Principal '{current_user.email}' exercised DPDP Sec 11 Right to Access."
    ))
    db.commit()
    return {
        "dpdp_act_reference": "Section 11 - Right to Access Personal Data",
        "exported_at": serialize_utc_dt(datetime.utcnow()),
        "user_account": {
            "id": current_user.id,
            "email": current_user.email,
            "full_name": current_user.full_name,
            "role": current_user.role,
            "designation": current_user.designation,
            "phone": current_user.phone,
            "status": current_user.status,
            "created_at": serialize_utc_dt(current_user.created_at),
            "last_login_at": serialize_utc_dt(current_user.last_login_at),
        },
        "employee_training_profile": {
            "employee_code": emp.employee_code,
            "department": emp.department,
            "training_status": emp.training_status,
            "assessment_status": emp.assessment_status,
            "certificate_id": emp.certificate_id,
        } if emp else None,
    }


@router.delete("/dpdp/erasure/{employee_id}")
def dpdp_erase_employee_pii(
    employee_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_company_admin)
):
    """
    DPDP Act 2023 — Section 12 (Right to Erasure of Personal Data).
    Irreversibly anonymizes employee PII while preserving anonymized statutory
    PoSH Act 2013 aggregate compliance counts for legal audit retention.
    """
    tenant_id = get_tenant_company_id(None, current_user, db)
    emp = db.query(Employee).filter(
        Employee.id == employee_id,
        Employee.company_id == tenant_id
    ).first()
    if not emp:
        raise HTTPException(status_code=404, detail="Employee record not found in your organisation")

    redacted_email = f"erased_{emp.id[:8]}@redacted.local"
    emp.first_name = "Redacted"
    emp.last_name = "User"
    emp.email = redacted_email
    emp.status = "ERASED"
    emp.updated_at = datetime.utcnow()

    db.add(AuditLog(
        company_id=tenant_id,
        actor_user_id=current_user.id,
        user_email=current_user.email,
        action="DPDP_DATA_ERASURE",
        entity_type="Employee",
        entity_id=emp.id,
        details=f"DPDP Sec 12 PII erasure executed for employee record {emp.id} by {current_user.email}."
    ))
    db.commit()
    return {
        "status": "erased",
        "dpdp_act_reference": "Section 12 - Right to Erasure",
        "employee_id": emp.id,
        "message": "Employee personal data has been irreversibly anonymized while preserving statutory compliance audit counts."
    }



