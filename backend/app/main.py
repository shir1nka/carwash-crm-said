import os
import json
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from app.database import engine, Base, async_session
from app.models.organization import Organization, Location
from app.models.user import User
from app.models.employee import Employee
from app.models.tariff import Tariff
from app.services import hash_password
from app.api.auth import router as auth_router
from app.api.visits import router as visits_router
from app.api.management import router as mgmt_router
from app.api.api_keys import router as api_keys_router
from app.seed_demo import seed_demo_data


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        if os.environ.get("RESET_DB") == "1":
            await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    async with async_session() as db:
        result = await db.execute(select(Organization).where(Organization.slug == "saas"))
        saas_org = result.scalar_one_or_none()
        if not saas_org:
            saas_org = Organization(name="SaaS Platform", slug="saas")
            db.add(saas_org)
            await db.flush()

        super_user = await db.execute(select(User).where(User.email == "admin@demo.com"))
        super_user = super_user.scalar_one_or_none()
        if super_user:
            super_user.organization_id = saas_org.id
            super_user.role = "super_admin"
        else:
            db.add(User(
                organization_id=saas_org.id,
                email="admin@demo.com",
                hashed_password=hash_password("admin123"),
                full_name="Super Admin",
                role="super_admin",
            ))
        await db.commit()

    await seed_demo_data()
    yield
    await engine.dispose()


app = FastAPI(
    title="CarWash CRM API",
    version="1.0.0",
    lifespan=lifespan,
    description="Enterprise car wash management system with AI-powered visit tracking, "
                "face recognition attendance, and comprehensive business analytics. "
                "Multi-tenant SaaS platform supporting unlimited locations, "
                "real-time camera feeds, and automated payroll calculations.",
    contact={"name": "CarWash CRM Support", "email": "support@carwashcrm.com"},
    license_info={"name": "MIT", "url": "https://opensource.org/licenses/MIT"},
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(visits_router)
app.include_router(mgmt_router)
app.include_router(api_keys_router)


@app.get("/health")
async def health():
    return {"status": "ok", "app": "CarWash CRM", "version": "1.0.0"}
