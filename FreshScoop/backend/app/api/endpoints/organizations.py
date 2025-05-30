from fastapi import APIRouter, Depends, HTTPException, status, Request, UploadFile, File, Form, Response
from sqlalchemy.orm import Session
from typing import List, Optional
import logging
import shutil
from ...database.config import get_db
from ...database.models import Organization, Feed
from ...schemas.feed import Organization as OrganizationSchema
from ...schemas.feed import OrganizationCreate
from ...services.auth import get_current_active_user, get_admin_user, get_current_user
router = APIRouter()
logger = logging.getLogger(__name__)

@router.get('/debug', response_model=dict)
async def debug_auth(request: Request):
    """
    Debug endpoint to check auth headers
    """
    headers = dict(request.headers)
    auth_header = headers.get('authorization', 'No auth header found')
    return {'message': 'Debug endpoint', 'auth_header': auth_header}

@router.get('/debug-token', response_model=dict)
async def debug_token(current_user=Depends(get_current_user)):
    """
    Debug endpoint to test token validation
    """
    return {'message': 'Token validation successful', 'user_email': current_user.email, 'user_id': current_user.id, 'is_admin': current_user.is_admin, 'is_active': current_user.is_active}

@router.get('/', response_model=List[OrganizationSchema])
async def get_organizations(skip: int=0, limit: int=100, region: Optional[str]=None, db: Session=Depends(get_db), current_user=Depends(get_current_active_user)):
    """
    Retrieve all organizations.
    Optionally filter by region if provided.
    """
    query = db.query(Organization)
    if region:
        query = query.filter(Organization.region == region)
    query = query.offset(skip).limit(limit)
    organizations = query.all()
    return organizations

@router.get('/validation/check-name', response_model=dict)
async def check_organization_name_exists(name: str, db: Session=Depends(get_db), current_user=Depends(get_current_active_user)):
    """
    Check if an organization with the given name already exists.
    Returns { "exists": true/false }
    """
    db_org = db.query(Organization).filter(Organization.name == name).first()
    return {'exists': db_org is not None}

@router.post('/', response_model=OrganizationSchema)
async def create_organization(organization: OrganizationCreate, db: Session=Depends(get_db), current_user=Depends(get_admin_user)):
    """
    Create a new organization (admin only).
    """
    db_org = db.query(Organization).filter(Organization.name == organization.name).first()
    if db_org:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Organization with name '{organization.name}' already exists")
    db_org = Organization(**organization.model_dump())
    db.add(db_org)
    db.commit()
    db.refresh(db_org)
    return db_org

@router.get('/{org_id}', response_model=OrganizationSchema)
async def get_organization(org_id: int, db: Session=Depends(get_db), current_user=Depends(get_current_active_user)):
    """
    Get a specific organization by ID.
    """
    db_org = db.query(Organization).filter(Organization.id == org_id).first()
    if db_org is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Organization not found')
    return db_org

@router.delete('/{org_id}')
async def delete_organization(org_id: int, db: Session=Depends(get_db), current_user=Depends(get_admin_user)):
    """
    Delete an organization and all its feeds (admin only).
    """
    db_org = db.query(Organization).filter(Organization.id == org_id).first()
    if db_org is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Organization not found')
    try:
        feeds_deleted = db.query(Feed).filter(Feed.organization_id == org_id).delete()
        db.delete(db_org)
        db.commit()
        return {'message': f'Organization {db_org.name} and {feeds_deleted} associated feeds deleted successfully'}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f'Error deleting organization: {str(e)}')

@router.put('/{org_id}/with-logo', response_model=OrganizationSchema)
async def update_organization_with_logo(org_id: int, name: str=Form(...), description: Optional[str]=Form(None), website: Optional[str]=Form(None), region: Optional[str]=Form(None), logo: Optional[UploadFile]=File(None), db: Session=Depends(get_db), current_user=Depends(get_admin_user)):
    """
    Update an organization with logo upload capability (admin only).
    """
    db_org = db.query(Organization).filter(Organization.id == org_id).first()
    if db_org is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Organization not found')
    db_org.name = name
    db_org.description = description if description else None
    db_org.website = website if website else None
    db_org.region = region if region else None
    if logo and logo.filename:
        try:
            contents = await logo.read()
            if len(contents) > 0:
                db_org.logo_data = contents
                db_org.logo_type = logo.content_type
        except Exception as e:
            logger.error(f'Error processing logo upload: {str(e)}')
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f'Error processing file upload: {str(e)}')
    try:
        db.commit()
        db.refresh(db_org)
        return db_org
    except Exception as e:
        db.rollback()
        logger.error(f'Database error updating organization: {str(e)}')
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f'Error updating organization: {str(e)}')

@router.get('/{org_id}/logo')
async def get_organization_logo(org_id: int, db: Session=Depends(get_db)):
    """
    Get the organization logo as binary data.
    This endpoint is public (no authentication required) to allow image loading in browsers.
    """
    db_org = db.query(Organization).filter(Organization.id == org_id).first()
    if db_org is None:
        empty_png = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82'
        return Response(content=empty_png, media_type='image/png', headers={'Access-Control-Allow-Origin': '*', 'Cache-Control': 'public, max-age=3600'})
    if not db_org.logo_data:
        empty_png = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82'
        return Response(content=empty_png, media_type='image/png', headers={'Access-Control-Allow-Origin': '*', 'Cache-Control': 'public, max-age=3600'})
    return Response(content=db_org.logo_data, media_type=db_org.logo_type or 'image/png', headers={'Access-Control-Allow-Origin': '*', 'Cache-Control': 'public, max-age=3600'})

@router.post('/with-logo', response_model=OrganizationSchema)
async def create_organization_with_logo(name: str=Form(...), description: Optional[str]=Form(None), website: Optional[str]=Form(None), region: Optional[str]=Form(None), logo: Optional[UploadFile]=File(None), db: Session=Depends(get_db), current_user=Depends(get_admin_user)):
    """
    Create a new organization with logo upload capability (admin only).
    """
    db_org = db.query(Organization).filter(Organization.name == name).first()
    if db_org:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Organization with name '{name}' already exists")
    db_org = Organization(name=name, description=description, website=website, region=region)
    if logo and logo.filename:
        try:
            contents = await logo.read()
            if len(contents) > 0:
                db_org.logo_data = contents
                db_org.logo_type = logo.content_type
        except Exception as e:
            logger.error(f'Error processing logo upload: {str(e)}')
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f'Error processing file upload: {str(e)}')
    try:
        db.add(db_org)
        db.commit()
        db.refresh(db_org)
        return db_org
    except Exception as e:
        db.rollback()
        logger.error(f'Database error creating organization: {str(e)}')
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f'Error creating organization: {str(e)}')