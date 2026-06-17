"""
Comprehensive demo data generator.
Creates realistic carwash business data for a 30-day period.
"""
import uuid
import random
import json
from datetime import datetime, timedelta, date, timezone
from sqlalchemy import select, func, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import Base, engine, async_session
from app.models.organization import Organization, Location
from app.models.user import User
from app.models.employee import Employee
from app.models.tariff import Tariff
from app.models.camera import Camera
from app.models.visit import Visit, VisitStatus
from app.models.shift import Shift
from app.models.attendance import AttendanceLog, AttendanceEvent
from app.models.client import Client
from app.models.audit_log import AuditLog
from app.services import hash_password

PLATE_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
CITIES = ["Ташкент", "Самарканд", "Бухара", "Фергана", "Андижан", "Наманган", "Нукус", "Карши", "Термез", "Джизак"]
STREETS = ["Амира Темура", "Мустакиллик", "Шота Руставели", "Бобура", "Навои", "Бунёдкор", "Чиланзар", "Юнусабад", "Мирабад", "Сергели"]
CAR_MODELS = ["Chevrolet Lacetti", "Chevrolet Spark", "Chevrolet Cobalt", "Chevrolet Malibu", "Chevrolet Tracker",
              "Daewoo Nexia", "Daewoo Matiz", "Hyundai Sonata", "Hyundai Elantra", "Kia Rio",
              "Kia Optima", "Toyota Camry", "Toyota Corolla", "Honda Accord", "BMW X5",
              "Mercedes-Benz E-Class", "Audi A6", "Lexus RX350", "Lada Vesta", "Renault Logan"]
SERVICES = [
    "Комплексная мойка", "Кузов (снаружи)", "Салон (внутри)", "Химчистка салона",
    "Полировка кузова", "Защитное покрытие", "Мойка двигателя", "Чернение резины",
    "Озонирование салона", "Мойка ковров", "Нано-мойка", "Экспресс-мойка",
    "Антидождь", "Броня фар", "Удаление царапин",
]
EMPLOYEE_NAMES = [
    "Алишер Каримов", "Бахром Азизов", "Владимир Смирнов", "Глеб Иванов",
    "Дмитрий Петров", "Евгений Сидоров", "Жамшид Рахимов", "Зафар Алимов",
    "Иван Козлов", "Кирилл Морозов", "Леонид Новиков", "Максим Фёдоров",
    "Никита Попов", "Олег Васильев", "Павел Захаров", "Руслан Магомедов",
    "Сергей Павлов", "Тимур Юсупов", "Улугбек Саидов", "Фаррух Мирзаев",
]
CLIENT_NAMES = [
    "Анвар", "Ботир", "Гульнара", "Дилшод", "Елена", "Жасур",
    "Зухра", "Ильхом", "Камила", "Лазиз", "Малика", "Нодира",
    "Отабек", "Равшан", "Саида", "Тохир", "Умида", "Феруза",
    "Хуршид", "Шахноза", "Эльдар", "Юлия", "Азиза", "Барно",
]


def random_plate():
    letters = ''.join(random.choices('ABCDEFGH', k=2))
    digits = ''.join(random.choices('0123456789', k=3))
    letters2 = ''.join(random.choices('ABCDEFGH', k=2))
    region = random.choice(['01', '10', '25', '30', '50', '70', '85', '90', '95', '99'])
    return f"{letters}{digits}{letters2}{region}"


def random_phone():
    prefixes = ['90', '91', '93', '94', '95', '97', '98', '99', '33', '55', '77', '88']
    return f"+998{random.choice(prefixes)}{''.join(random.choices('0123456789', k=7))}"


async def seed_demo_data():
    async with async_session() as db:
        # Check if data already exists
        result = await db.execute(select(func.count(Organization.id)))
        count = result.scalar()
        if count > 0:
            print("Data already exists, skipping seed.")
            return

        org_id = str(uuid.uuid4())
        org = Organization(
            id=org_id, name="Demo Мойка", slug="demo-moyka",
            address="г. Ташкент, ул. Амира Темура, 100",
            phone="+998712345678", is_active=True,
        )
        db.add(org)

        locations = []
        loc_names = ["Северный филиал", "Южный филиал", "Центральный филиал"]
        for loc_name in loc_names:
            loc_id = str(uuid.uuid4())
            loc = Location(
                id=loc_id, organization_id=org_id, name=loc_name,
                address=f"г. {random.choice(CITIES)}, ул. {random.choice(STREETS)}, д. {random.randint(1, 200)}",
                phone=random_phone(), post_count=random.randint(3, 8), is_active=True,
            )
            locations.append(loc)
            db.add(loc)

        # Admin user
        admin = User(
            id=str(uuid.uuid4()), organization_id=org_id,
            email="demo@moyka.uz", hashed_password=hash_password("demo123"),
            full_name="Администратор Demo", role="admin", is_active=True,
        )
        db.add(admin)

        # Employees per location
        all_employees = []
        for loc in locations:
            for name in random.sample(EMPLOYEE_NAMES, random.randint(5, 10)):
                emp = Employee(
                    id=str(uuid.uuid4()), location_id=loc.id, full_name=name,
                    phone=random_phone(), is_active=True,
                    payment_type=random.choice(["percent", "fixed", "mixed"]),
                    payment_value=random.choice([20, 25, 30, 35, 40]),
                    fixed_salary=random.choice([0, 0, 0, 100000, 150000, 200000]) if random.random() > 0.5 else 0,
                )
                all_employees.append(emp)
                db.add(emp)

        # Tariffs per location
        all_tariffs = []
        for loc in locations:
            base_services = random.sample(SERVICES, random.randint(4, 8))
            for svc in base_services:
                tariff = Tariff(
                    id=str(uuid.uuid4()), location_id=loc.id, code=svc[:3].upper() + str(random.randint(10, 99)),
                    name=svc,
                    price=random.choice([30000, 40000, 50000, 60000, 70000, 80000, 100000, 120000, 150000, 200000]),
                    duration_minutes=random.choice([15, 20, 30, 40, 45, 60, 90]),
                    is_active=True,
                )
                all_tariffs.append(tariff)
                db.add(tariff)

        # Cameras per location
        for loc in locations:
            for i in range(1, random.randint(2, 5)):
                cam = Camera(
                    id=str(uuid.uuid4()), location_id=loc.id,
                    name=f"Камера {i} ({loc.name})",
                    rtsp_url=f"rtsp://192.168.1.{random.randint(100, 200)}:554/stream{i}",
                    entry_camera=i == 1,
                    is_active=True,
                )
                db.add(cam)

        await db.commit()

        # Generate 60 days of historical data
        today = date.today()
        all_clients = {}
        all_visits = []
        total_visits_generated = 0

        for day_offset in range(60, -1, -1):
            cur_date = today - timedelta(days=day_offset)
            if cur_date == today:
                continue  # skip today (already has seed data or will be created live)

            for loc in locations:
                loc_emps = [e for e in all_employees if e.location_id == loc.id]
                loc_tariffs = [t for t in all_tariffs if t.location_id == loc.id]
                if not loc_emps or not loc_tariffs:
                    continue

                visits_count = random.randint(3, 15)
                for _ in range(visits_count):
                    plate = random_plate()
                    tariff = random.choice(loc_tariffs)
                    emp = random.choice(loc_emps)
                    entered_hour = random.randint(8, 20)
                    entered_min = random.randint(0, 59)
                    entered_at = datetime(cur_date.year, cur_date.month, cur_date.day, entered_hour, entered_min, tzinfo=timezone.utc)
                    duration = timedelta(minutes=tariff.duration_minutes + random.randint(-5, 15))
                    exited_at = entered_at + duration

                    status = random.choices(
                        [VisitStatus.completed, VisitStatus.exited, VisitStatus.washing, VisitStatus.at_post],
                        weights=[70, 15, 10, 5],
                    )[0]
                    if status == VisitStatus.completed or status == VisitStatus.exited:
                        pass
                    else:
                        exited_at = None

                    # Find or create client
                    client_key = plate
                    if client_key not in all_clients:
                        client = Client(
                            id=str(uuid.uuid4()),
                            plate_number=plate,
                            full_name=random.choice(CLIENT_NAMES) + " " + random.choice(CLIENT_NAMES) if random.random() > 0.3 else None,
                            phone=random_phone() if random.random() > 0.4 else None,
                            notes=random.choice(["VIP-клиент", "Постоянный клиент", "Рекомендует друзьям", "Часто берёт доп. услуги", None, None, None]),
                            first_seen=entered_at,
                            last_seen=entered_at,
                        )
                        all_clients[client_key] = client
                        db.add(client)
                    else:
                        client = all_clients[client_key]
                        client.last_seen = max(client.last_seen, entered_at)

                    post_num = random.randint(1, loc.post_count)
                    visit = Visit(
                        id=str(uuid.uuid4()), location_id=loc.id, client_id=client.id,
                        post_number=post_num, plate_number=plate,
                        tariff_id=tariff.id, tariff_code=tariff.code, tariff_price=tariff.price,
                        employee_id=emp.id, status=status,
                        entered_at=entered_at, exited_at=exited_at,
                        created_at=entered_at,
                    )
                    all_visits.append(visit)
                    db.add(visit)
                    total_visits_generated += 1

                # Create shifts for each day
                if day_offset < 30:  # Only last 30 days
                    shift_emps = random.sample(loc_emps, min(random.randint(1, 3), len(loc_emps)))
                    opened_at = datetime(cur_date.year, cur_date.month, cur_date.day, random.randint(7, 9), random.randint(0, 59), tzinfo=timezone.utc)
                    closed_at = datetime(cur_date.year, cur_date.month, cur_date.day, random.randint(18, 22), random.randint(0, 59), tzinfo=timezone.utc)
                    shift = Shift(
                        id=str(uuid.uuid4()), location_id=loc.id, date=cur_date,
                        opened_at=opened_at, closed_at=closed_at, is_open=False,
                        opened_by="auto", closed_by="auto",
                    )
                    db.add(shift)

                    # Create attendance for shift employees
                    for semp in shift_emps:
                        check_in = opened_at + timedelta(minutes=random.randint(0, 30))
                        check_out = closed_at - timedelta(minutes=random.randint(0, 60))
                        log = AttendanceLog(
                            id=str(uuid.uuid4()), location_id=loc.id,
                            employee_id=semp.id, shift_id=shift.id,
                            event=AttendanceEvent.check_in,
                            timestamp=check_in,
                        )
                        db.add(log)
                        log2 = AttendanceLog(
                            id=str(uuid.uuid4()), location_id=loc.id,
                            employee_id=semp.id, shift_id=shift.id,
                            event=AttendanceEvent.check_out,
                            timestamp=check_out,
                        )
                        db.add(log2)

        # Update client visit counts and total_spent from actual visits
        client_totals = {}
        for v in all_visits:
            cid = v.client_id
            if cid not in client_totals:
                client_totals[cid] = {"count": 0, "spent": 0}
            client_totals[cid]["count"] += 1
            client_totals[cid]["spent"] += (v.tariff_price or 0)

        for cid, vals in client_totals.items():
            client = await db.get(Client, cid)
            if client:
                client.visit_count = vals["count"]
                client.total_spent = vals["spent"]

        await db.commit()
        print(f"✅ Demo data seeded: {len(locations)} locations, {len(all_employees)} employees, "
              f"{len(all_tariffs)} tariffs, {len(all_clients)} clients, {total_visits_generated} visits")
