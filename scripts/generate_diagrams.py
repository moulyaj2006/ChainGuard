"""
Generates high-resolution Chen E-R Diagrams and Relational Schema Diagrams
for the ChainGuard DBMS Mini-Project Report.
"""

import os
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = Path(__file__).resolve().parent.parent / "docs"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def get_font(size: int, bold: bool = False, italic: bool = False):
    candidates = []
    if bold and italic:
        candidates = ["C:/Windows/Fonts/timesbi.ttf", "C:/Windows/Fonts/arialbi.ttf"]
    elif bold:
        candidates = ["C:/Windows/Fonts/timesbd.ttf", "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/calibrib.ttf"]
    elif italic:
        candidates = ["C:/Windows/Fonts/timesi.ttf", "C:/Windows/Fonts/ariali.ttf", "C:/Windows/Fonts/calibrii.ttf"]
    else:
        candidates = ["C:/Windows/Fonts/times.ttf", "C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/calibri.ttf"]
    for p in candidates:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


FONT_TITLE = get_font(22, bold=True)
FONT_ENTITY = get_font(15, bold=True)
FONT_REL = get_font(12, bold=True)
FONT_ATTR = get_font(12, bold=False)
FONT_ATTR_PK = get_font(12, bold=True)
FONT_CARD = get_font(14, bold=True)

FONT_SCH_HDR = get_font(15, bold=True)
FONT_SCH_COL = get_font(13, bold=False)
FONT_SCH_PK = get_font(13, bold=True)
FONT_SCH_FK = get_font(13, italic=True)


def draw_centered_text(draw, xy, text, font, fill="#111827", underline=False):
    cx, cy = xy
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    tx = cx - tw / 2
    ty = cy - th / 2 - 2
    draw.text((tx, ty), text, font=font, fill=fill)
    if underline:
        uy = ty + th + 3
        draw.line([(tx, uy), (tx + tw, uy)], fill=fill, width=2)


def draw_entity(draw, cx, cy, w, h, name):
    x0, y0, x1, y1 = cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2
    draw.rectangle([x0, y0, x1, y1], fill="#D1E7DD", outline="#1F2937", width=2)
    draw_centered_text(draw, (cx, cy), name, FONT_ENTITY, "#0F172A")
    return (cx, cy, w, h)


def draw_diamond(draw, cx, cy, w, h, label):
    pts = [(cx, cy - h / 2), (cx + w / 2, cy), (cx, cy + h / 2), (cx - w / 2, cy)]
    draw.polygon(pts, fill="#FFF3CD", outline="#1F2937", width=2)
    lines = label.split("\n")
    if len(lines) == 1:
        draw_centered_text(draw, (cx, cy), label, FONT_REL, "#111827")
    else:
        draw_centered_text(draw, (cx, cy - 8), lines[0], FONT_REL, "#111827")
        draw_centered_text(draw, (cx, cy + 8), lines[1], FONT_REL, "#111827")
    return (cx, cy, w, h)


def draw_oval(draw, cx, cy, rx, ry, label, is_pk=False, is_fk=False):
    draw.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill="#F8FAFC", outline="#334155", width=2 if is_pk else 1)
    font = FONT_ATTR_PK if is_pk else FONT_ATTR
    txt = f"{label} (FK)" if is_fk and "(FK)" not in label else label
    draw_centered_text(draw, (cx, cy), txt, font, "#0F172A", underline=is_pk)


def connect_er(draw, p1, p2, card_text=None, card_pos=0.42):
    draw.line([p1, p2], fill="#334155", width=2)
    if card_text:
        lx = p1[0] + (p2[0] - p1[0]) * card_pos
        ly = p1[1] + (p2[1] - p1[1]) * card_pos
        # offset perpendicular slightly
        dx = p2[0] - p1[0]
        dy = p2[1] - p1[1]
        length = math.hypot(dx, dy) or 1
        ox = -dy / length * 14
        oy = dx / length * 14
        draw_centered_text(draw, (lx + ox, ly + oy), card_text, FONT_CARD, "#1E293B")


def generate_er_system():
    """Figure 2.1.1: ChainGuard System Platform E-R Diagram (Chen Notation)."""
    W, H = 2200, 1400
    img = Image.new("RGB", (W, H), "#FFFFFF")
    draw = ImageDraw.Draw(img)

    # Entities positions
    E = {
        "CONN": (450, 340, 230, 56),
        "REL": (780, 845, 235, 56),
        "RULES": (1760, 340, 240, 56),
        "AUDITS": (1110, 620, 220, 56),
        "DISC": (1720, 640, 240, 56),
        "ALERTS": (1720, 990, 210, 56),
        "SNAP": (450, 1150, 230, 56),
        "SCHG": (1010, 1150, 220, 56),
        "BKUP": (165, 650, 220, 56),
        "QPERF": (1100, 220, 260, 56),
    }

    # Diamonds (Relationships)
    D = {
        "CON_REL": (630, 600, 140, 84, "LINKS"),
        "CON_SNAP": (450, 840, 140, 84, "CAPTURES"),
        "SNAP_CHG": (730, 1150, 150, 84, "DETECTS"),
        "CON_BKUP": (240, 495, 130, 80, "BACKS UP"),
        "CON_PERF": (770, 270, 140, 84, "EXECUTES"),
        "AUD_DISC": (1415, 630, 140, 84, "RECORDS"),
        "AUD_ALRT": (1415, 835, 140, 84, "TRIGGERS"),
        "CON_AUD": (780, 480, 140, 84, "AUDITS"),
        "RUL_AUD": (1450, 460, 140, 84, "APPLIES"),
    }

    # Draw relationship lines first (behind shapes)
    connect_er(draw, E["CONN"][:2], D["CON_REL"][:2], "1", 0.52)
    connect_er(draw, D["CON_REL"][:2], E["REL"][:2], "N", 0.48)

    connect_er(draw, E["CONN"][:2], D["CON_SNAP"][:2], "1", 0.68)
    connect_er(draw, D["CON_SNAP"][:2], E["SNAP"][:2], "N", 0.55)

    connect_er(draw, E["SNAP"][:2], D["SNAP_CHG"][:2], "1", 0.55)
    connect_er(draw, D["SNAP_CHG"][:2], E["SCHG"][:2], "N", 0.45)

    connect_er(draw, E["CONN"][:2], D["CON_BKUP"][:2], "1", 0.55)
    connect_er(draw, D["CON_BKUP"][:2], E["BKUP"][:2], "N", 0.5)

    connect_er(draw, E["CONN"][:2], D["CON_PERF"][:2], "1", 0.52)
    connect_er(draw, D["CON_PERF"][:2], E["QPERF"][:2], "N", 0.48)

    connect_er(draw, E["CONN"][:2], D["CON_AUD"][:2], "1", 0.55)
    connect_er(draw, D["CON_AUD"][:2], E["AUDITS"][:2], "N", 0.45)

    connect_er(draw, E["RULES"][:2], D["RUL_AUD"][:2], "M", 0.5)
    connect_er(draw, D["RUL_AUD"][:2], E["AUDITS"][:2], "N", 0.5)

    connect_er(draw, E["AUDITS"][:2], D["AUD_DISC"][:2], "1", 0.55)
    connect_er(draw, D["AUD_DISC"][:2], E["DISC"][:2], "N", 0.45)

    connect_er(draw, E["AUDITS"][:2], D["AUD_ALRT"][:2], "1", 0.52)
    connect_er(draw, D["AUD_ALRT"][:2], E["ALERTS"][:2], "N", 0.48)

    # Attribute ovals per entity
    attrs = [
        # SYSTEM_CONNECTIONS
        ("CONN", [(260, 165, 42, 22, "id", True, False), (380, 135, 55, 22, "name", False, False),
                  (505, 135, 58, 22, "db_type", False, False), (630, 175, 76, 22, "database_name", False, False),
                  (210, 235, 58, 22, "file_path", False, False), (195, 310, 48, 22, "status", False, False)]),
        # QUERY_PERFORMANCE_LOGS
        ("QPERF", [(920, 95, 42, 22, "id", True, False), (1055, 80, 82, 22, "connection_id", False, True),
                   (1215, 95, 72, 22, "query_type", False, False), (1335, 155, 92, 22, "execution_time_ms", False, False),
                   (1325, 235, 52, 22, "is_slow", False, False), (1265, 315, 72, 22, "executed_at", False, False)]),
        # VALIDATION_RULES
        ("RULES", [(1600, 175, 42, 22, "id", True, False), (1715, 155, 65, 22, "rule_code", False, False),
                   (1840, 165, 55, 22, "name", False, False), (1955, 225, 65, 22, "rule_type", False, False),
                   (1975, 320, 62, 22, "severity", False, False), (1950, 410, 68, 22, "is_enabled", False, False)]),
        # SYSTEM_AUDITS
        ("AUDITS", [(980, 465, 42, 22, "id", True, False), (1105, 445, 66, 22, "audit_type", False, False),
                    (1225, 470, 55, 22, "status", False, False), (985, 760, 78, 22, "total_records", False, False),
                    (1130, 795, 86, 22, "matching_count", False, False), (1255, 745, 88, 22, "consistency_score", False, False)]),
        # SYSTEM_DISCREPANCIES
        ("DISC", [(1610, 500, 42, 22, "id", True, False), (1740, 490, 68, 22, "audit_id", False, True),
                  (1900, 525, 92, 22, "discrepancy_type", False, False), (1960, 620, 70, 22, "table_name", False, False),
                  (1950, 710, 65, 22, "record_id", False, False), (1850, 780, 56, 22, "status", False, False)]),
        # SYSTEM_ALERTS
        ("ALERTS", [(1930, 905, 42, 22, "id", True, False), (1955, 985, 68, 22, "audit_id", False, True),
                    (1940, 1065, 66, 22, "alert_type", False, False), (1835, 1140, 58, 22, "severity", False, False),
                    (1705, 1155, 52, 22, "status", False, False), (1575, 1135, 55, 22, "is_read", False, False)]),
        # SCHEMA_SNAPSHOTS
        ("SNAP", [(245, 1055, 42, 22, "id", True, False), (215, 1135, 80, 22, "connection_id", False, True),
                  (245, 1225, 78, 22, "database_name", False, False), (385, 1295, 76, 22, "schema_hash", False, False),
                  (540, 1295, 66, 22, "table_count", False, False)]),
        # SCHEMA_CHANGES
        ("SCHG", [(885, 1295, 42, 22, "id", True, False), (1025, 1310, 86, 22, "current_snap_id", False, True),
                  (1165, 1280, 72, 22, "change_type", False, False), (1245, 1195, 66, 22, "table_name", False, False),
                  (1225, 1095, 72, 22, "column_name", False, False), (1085, 1020, 64, 22, "severity", False, False)]),
        # DATABASE_BACKUPS
        ("BKUP", [(90, 525, 42, 22, "id", True, False), (85, 595, 68, 22, "backup_type", False, False),
                  (85, 730, 50, 22, "status", False, False), (165, 800, 82, 22, "backup_filename", False, False),
                  (165, 870, 86, 22, "checksum_sha256", False, False)]),
        # SYSTEM_RELATIONSHIPS
        ("REL", [(630, 795, 42, 22, "id", True, False), (875, 735, 88, 22, "source_conn_id", False, True),
                 (985, 850, 88, 22, "target_conn_id", False, True), (695, 945, 76, 22, "source_table", False, False),
                 (860, 945, 76, 22, "target_table", False, False)]),
    ]

    for ent_key, oval_list in attrs:
        ecx, ecy = E[ent_key][:2]
        for ox, oy, rx, ry, lbl, pk, fk in oval_list:
            draw.line([(ecx, ecy), (ox, oy)], fill="#64748B", width=1)
            draw_oval(draw, ox, oy, rx, ry, lbl, is_pk=pk, is_fk=fk)

    # Draw entities and diamonds on top of lines
    labels = {
        "CONN": "SYSTEM_CONNECTIONS",
        "REL": "SYSTEM_RELATIONSHIPS",
        "RULES": "VALIDATION_RULES",
        "AUDITS": "SYSTEM_AUDITS",
        "DISC": "SYSTEM_DISCREPANCIES",
        "ALERTS": "SYSTEM_ALERTS",
        "SNAP": "SCHEMA_SNAPSHOTS",
        "SCHG": "SCHEMA_CHANGES",
        "BKUP": "DATABASE_BACKUPS",
        "QPERF": "QUERY_PERFORMANCE_LOGS",
    }
    for k, (cx, cy, w, h) in E.items():
        draw_entity(draw, cx, cy, w, h, labels[k])

    for k, (cx, cy, w, h, lbl) in D.items():
        draw_diamond(draw, cx, cy, w, h, lbl)

    img.save(OUT_DIR / "ChainGuard_ER_Diagram.png", dpi=(300, 300))


def generate_er_domain():
    """Figure 2.1.2: Monitored Banking & E-Commerce Domain E-R Diagram."""
    W, H = 2000, 1180
    img = Image.new("RGB", (W, H), "#FFFFFF")
    draw = ImageDraw.Draw(img)

    # Left side: Banking Core (bank_primary.db) | Right side: E-Commerce Cross-DB (chainguard.db)
    draw.rectangle([30, 30, 740, 1140], outline="#CBD5E1", width=2)
    draw_centered_text(draw, (385, 60), "Monitored Banking Core (bank_primary.db)", FONT_CARD, "#334155")

    draw.rectangle([770, 30, 1970, 1140], outline="#CBD5E1", width=2)
    draw_centered_text(draw, (1370, 60), "Monitored E-Commerce Microservice Domain (chainguard.db)", FONT_CARD, "#334155")

    E = {
        # Banking
        "BCUST": (350, 240, 180, 52),
        "BACC": (350, 560, 180, 52),
        "BTXN": (350, 890, 200, 52),
        "BEMP": (585, 1020, 175, 52),
        # E-Commerce
        "ECUST": (1020, 240, 190, 52),
        "EORD": (1020, 560, 180, 52),
        "EPAY": (1020, 910, 185, 52),
        "ESHIP": (1360, 910, 195, 52),
        "EITM": (1390, 560, 210, 52),
        "EPROD": (1720, 560, 190, 52),
        "EINV": (1720, 240, 195, 52),
    }

    D = {
        "B_OWNS": (350, 400, 120, 72, "OWNS"),
        "B_EXEC": (350, 725, 130, 72, "RECORDS"),
        "E_PLACES": (1020, 400, 130, 72, "PLACES"),
        "E_PAID": (1020, 735, 130, 72, "PAID BY"),
        "E_SHP": (1210, 735, 140, 72, "SHIPPED IN"),
        "E_CONT": (1205, 560, 130, 72, "CONTAINS"),
        "E_REF": (1560, 560, 125, 72, "LINKS"),
        "E_STCK": (1720, 400, 130, 72, "TRACKS"),
    }

    connect_er(draw, E["BCUST"][:2], D["B_OWNS"][:2], "1", 0.55)
    connect_er(draw, D["B_OWNS"][:2], E["BACC"][:2], "N", 0.45)
    connect_er(draw, E["BACC"][:2], D["B_EXEC"][:2], "1", 0.55)
    connect_er(draw, D["B_EXEC"][:2], E["BTXN"][:2], "N", 0.45)

    connect_er(draw, E["ECUST"][:2], D["E_PLACES"][:2], "1", 0.55)
    connect_er(draw, D["E_PLACES"][:2], E["EORD"][:2], "N", 0.45)
    connect_er(draw, E["EORD"][:2], D["E_PAID"][:2], "1", 0.55)
    connect_er(draw, D["E_PAID"][:2], E["EPAY"][:2], "N", 0.45)
    connect_er(draw, E["EORD"][:2], D["E_SHP"][:2], "1", 0.55)
    connect_er(draw, D["E_SHP"][:2], E["ESHIP"][:2], "N", 0.45)
    connect_er(draw, E["EORD"][:2], D["E_CONT"][:2], "1", 0.52)
    connect_er(draw, D["E_CONT"][:2], E["EITM"][:2], "N", 0.48)
    connect_er(draw, E["EITM"][:2], D["E_REF"][:2], "N", 0.52)
    connect_er(draw, D["E_REF"][:2], E["EPROD"][:2], "1", 0.48)
    connect_er(draw, E["EPROD"][:2], D["E_STCK"][:2], "1", 0.55)
    connect_er(draw, D["E_STCK"][:2], E["EINV"][:2], "1", 0.45)

    attrs = [
        ("BCUST", [(155, 165, 62, 20, "customer_id", True, False), (290, 130, 56, 20, "full_name", False, False),
                   (440, 130, 44, 20, "email", False, False), (555, 180, 60, 20, "kyc_status", False, False)]),
        ("BACC", [(145, 505, 60, 20, "account_id", True, False), (145, 570, 72, 20, "customer_id", False, True),
                  (155, 635, 50, 20, "balance", False, False), (545, 560, 70, 20, "account_type", False, False)]),
        ("BTXN", [(140, 845, 48, 20, "txn_id", True, False), (140, 915, 70, 20, "account_id", False, True),
                  (210, 1005, 52, 20, "amount", False, False), (355, 1020, 54, 20, "txn_type", False, False)]),
        ("BEMP", [(520, 915, 68, 20, "employee_id", True, False), (665, 920, 56, 20, "full_name", False, False),
                  (670, 1095, 64, 20, "department", False, False)]),
        ("ECUST", [(860, 165, 62, 20, "customer_id", True, False), (1020, 135, 45, 20, "name", False, False),
                   (1170, 165, 45, 20, "email", False, False), (1210, 240, 42, 20, "tier", False, False)]),
        ("EORD", [(855, 505, 52, 20, "order_id", True, False), (855, 575, 72, 20, "customer_id", False, True),
                  (875, 645, 68, 20, "total_amount", False, False)]),
        ("EPAY", [(855, 860, 62, 20, "payment_id", True, False), (855, 935, 60, 20, "order_id", False, True),
                  (950, 1030, 82, 20, "payment_amount", False, False), (1120, 1030, 76, 20, "payment_status", False, False)]),
        ("ESHIP", [(1300, 1035, 66, 20, "shipment_id", True, False), (1450, 1035, 62, 20, "order_id", False, True),
                   (1560, 910, 82, 20, "tracking_number", False, False)]),
        ("EITM", [(1320, 435, 48, 20, "item_id", True, False), (1440, 435, 60, 20, "order_id", False, True),
                  (1445, 675, 66, 20, "product_id", False, True), (1325, 675, 56, 20, "quantity", False, False)]),
        ("EPROD", [(1885, 485, 58, 20, "product_id", True, False), (1890, 560, 42, 20, "sku", False, False),
                   (1880, 645, 60, 20, "unit_price", False, False), (1730, 685, 76, 20, "stock_quantity", False, False)]),
        ("EINV", [(1570, 165, 64, 20, "inventory_id", True, False), (1720, 130, 68, 20, "product_id", False, True),
                  (1875, 165, 86, 20, "quantity_available", False, False), (1870, 315, 86, 20, "quantity_reserved", False, False)]),
    ]
    for ent_key, oval_list in attrs:
        ecx, ecy = E[ent_key][:2]
        for ox, oy, rx, ry, lbl, pk, fk in oval_list:
            draw.line([(ecx, ecy), (ox, oy)], fill="#64748B", width=1)
            draw_oval(draw, ox, oy, rx, ry, lbl, is_pk=pk, is_fk=fk)

    labels = {
        "BCUST": "CUSTOMERS", "BACC": "ACCOUNTS", "BTXN": "TRANSACTIONS", "BEMP": "EMPLOYEES",
        "ECUST": "EC_CUSTOMERS", "EORD": "EC_ORDERS", "EPAY": "EC_PAYMENTS", "ESHIP": "EC_SHIPMENTS",
        "EITM": "EC_ORDER_ITEMS", "EPROD": "EC_PRODUCTS", "EINV": "EC_INVENTORY",
    }
    for k, (cx, cy, w, h) in E.items():
        draw_entity(draw, cx, cy, w, h, labels[k])
    for k, (cx, cy, w, h, lbl) in D.items():
        draw_diamond(draw, cx, cy, w, h, lbl)

    img.save(OUT_DIR / "ChainGuard_ER_Diagram_Domain.png", dpi=(300, 300))


def draw_schema_table(draw, x, y, title, cols, col_w=135, row_h=38):
    """Draws a classic DBMS relational schema block with underlined PKs and italic FKs."""
    draw.text((x, y - 22), title, font=FONT_SCH_HDR, fill="#0F172A")
    boxes = {}
    cur_x = x
    for cname, kind in cols:
        w = max(col_w, len(cname) * 8 + 22)
        draw.rectangle([cur_x, y, cur_x + w, y + row_h], fill="#FFFFFF", outline="#1F2937", width=2)
        font = FONT_SCH_PK if kind == "PK" else (FONT_SCH_FK if kind == "FK" else FONT_SCH_COL)
        draw_centered_text(draw, (cur_x + w / 2, y + row_h / 2), cname, font, "#111827", underline=(kind == "PK"))
        boxes[cname] = (cur_x, y, cur_x + w, y + row_h)
        cur_x += w
    return boxes, cur_x


def draw_arrow_orth(draw, p_start, p_end, via_pts=None, color="#1F2937"):
    pts = [p_start] + (via_pts or []) + [p_end]
    draw.line(pts, fill=color, width=2)
    # arrowhead pointing to p_end
    px, py = pts[-2]
    ex, ey = p_end
    ang = math.atan2(ey - py, ex - px)
    ah = 10
    p_a = (ex - ah * math.cos(ang - 0.45), ey - ah * math.sin(ang - 0.45))
    p_b = (ex - ah * math.cos(ang + 0.45), ey - ah * math.sin(ang + 0.45))
    draw.polygon([p_end, p_a, p_b], fill=color)


def generate_schema_diagrams():
    """Generates Part 1 (System Platform) and Part 2 (Monitored Banking & E-Commerce) Schema Diagrams."""
    # PART 1: SYSTEM PLATFORM SCHEMA DIAGRAM
    W, H = 1850, 1500
    img1 = Image.new("RGB", (W, H), "#FFFFFF")
    d1 = ImageDraw.Draw(img1)

    t_defs = [
        ("SYSTEM_CONNECTIONS", 170, 75, [("id", "PK"), ("name", ""), ("db_type", ""), ("database_name", ""), ("file_path", ""), ("status", ""), ("created_at", "")]),
        ("SYSTEM_RELATIONSHIPS", 170, 195, [("id", "PK"), ("name", ""), ("source_conn_id", "FK"), ("source_table", ""), ("target_conn_id", "FK"), ("target_table", ""), ("relationship_type", "")]),
        ("SYSTEM_VALIDATION_RULES", 170, 315, [("id", "PK"), ("rule_code", ""), ("name", ""), ("rule_type", ""), ("severity", ""), ("is_enabled", "")]),
        ("SYSTEM_AUDITS", 170, 435, [("id", "PK"), ("audit_type", ""), ("name", ""), ("status", ""), ("total_records", ""), ("matching_count", ""), ("consistency_score", "")]),
        ("SYSTEM_DISCREPANCIES", 170, 555, [("id", "PK"), ("audit_id", "FK"), ("discrepancy_type", ""), ("severity", ""), ("table_name", ""), ("record_id", ""), ("status", "")]),
        ("SYSTEM_ALERTS", 170, 675, [("id", "PK"), ("audit_id", "FK"), ("alert_type", ""), ("severity", ""), ("title", ""), ("status", ""), ("is_read", "")]),
        ("SCHEMA_SNAPSHOTS", 170, 795, [("id", "PK"), ("connection_id", "FK"), ("database_name", ""), ("snapshot_label", ""), ("table_count", ""), ("schema_hash", "")]),
        ("SCHEMA_CHANGES", 170, 915, [("id", "PK"), ("connection_id", "FK"), ("previous_snapshot_id", "FK"), ("current_snapshot_id", "FK"), ("change_type", ""), ("table_name", ""), ("severity", "")]),
        ("DATABASE_BACKUPS", 170, 1035, [("id", "PK"), ("connection_id", "FK"), ("database_name", ""), ("backup_filename", ""), ("backup_type", ""), ("status", "")]),
        ("QUERY_PERFORMANCE_LOGS", 170, 1155, [("id", "PK"), ("connection_id", "FK"), ("database_name", ""), ("query_type", ""), ("execution_time_ms", ""), ("is_slow", ""), ("status", "")]),
        ("SYSTEM_SETTINGS", 170, 1275, [("setting_key", "PK"), ("setting_value", ""), ("description", ""), ("updated_at", "")]),
        ("PRIMARY_LEDGER & REPLICA_LEDGER", 170, 1395, [("txn_id", "PK"), ("account_id", ""), ("customer_name", ""), ("amount", ""), ("currency", ""), ("status", "")]),
    ]

    boxes = {}
    for name, x, y, cols in t_defs:
        b, _ = draw_schema_table(d1, x, y, name, cols, col_w=130, row_h=38)
        boxes[name] = b

    # FK arrows routed cleanly along left & right channels
    conn_pk = (boxes["SYSTEM_CONNECTIONS"]["id"][0], (boxes["SYSTEM_CONNECTIONS"]["id"][1] + boxes["SYSTEM_CONNECTIONS"]["id"][3]) / 2)

    # Left channel arrows -> SYSTEM_CONNECTIONS.id
    left_links = [
        ("SYSTEM_RELATIONSHIPS", "source_conn_id", 130),
        ("SCHEMA_SNAPSHOTS", "connection_id", 105),
        ("SCHEMA_CHANGES", "connection_id", 82),
        ("DATABASE_BACKUPS", "connection_id", 60),
        ("QUERY_PERFORMANCE_LOGS", "connection_id", 38),
    ]
    for tbl, col, lane_x in left_links:
        bx = boxes[tbl][col]
        sy = bx[3]
        sx = (bx[0] + bx[2]) / 2
        draw_arrow_orth(d1, (sx, sy), conn_pk, [(sx, sy + 12), (lane_x, sy + 12), (lane_x, conn_pk[1])])

    # Right channel arrows -> SYSTEM_AUDITS.id & SCHEMA_SNAPSHOTS.id
    aud_pk = (boxes["SYSTEM_AUDITS"]["id"][0] + 20, boxes["SYSTEM_AUDITS"]["id"][3])
    for tbl, col, lane_x in [("SYSTEM_DISCREPANCIES", "audit_id", 1380), ("SYSTEM_ALERTS", "audit_id", 1420)]:
        bx = boxes[tbl][col]
        sx = (bx[0] + bx[2]) / 2
        sy = bx[3]
        draw_arrow_orth(d1, (sx, sy), (boxes["SYSTEM_AUDITS"]["id"][0], boxes["SYSTEM_AUDITS"]["id"][1] + 19),
                        [(sx, sy + 10), (140, sy + 10), (140, boxes["SYSTEM_AUDITS"]["id"][1] + 19)], color="#1D4ED8")

    # SCHEMA_CHANGES -> SCHEMA_SNAPSHOTS (exit from bottom of SCHEMA_CHANGES so arrows never cross its title!)
    snap_pk_left = (boxes["SCHEMA_SNAPSHOTS"]["id"][0], boxes["SCHEMA_SNAPSHOTS"]["id"][1] + 19)
    for col, off, lane_x in [("previous_snapshot_id", 12, 128), ("current_snapshot_id", 22, 150)]:
        bx = boxes["SCHEMA_CHANGES"][col]
        sx = (bx[0] + bx[2]) / 2
        sy = bx[3]
        draw_arrow_orth(d1, (sx, sy), snap_pk_left,
                        [(sx, sy + off), (lane_x, sy + off), (lane_x, snap_pk_left[1])], color="#047857")

    img1.save(OUT_DIR / "ChainGuard_Schema_Diagram_Part1.png", dpi=(300, 300))

    # PART 2: MONITORED BANKING & E-COMMERCE SCHEMA DIAGRAM
    W2, H2 = 1800, 1420
    img2 = Image.new("RGB", (W2, H2), "#FFFFFF")
    d2 = ImageDraw.Draw(img2)

    t_defs2 = [
        ("CUSTOMERS (bank_primary.db)", 190, 75, [("customer_id", "PK"), ("full_name", ""), ("email", ""), ("phone", ""), ("kyc_status", ""), ("created_at", "")]),
        ("ACCOUNTS (bank_primary.db)", 190, 195, [("account_id", "PK"), ("customer_id", "FK"), ("account_type", ""), ("balance", ""), ("currency", ""), ("status", "")]),
        ("TRANSACTIONS (bank_primary.db)", 190, 315, [("txn_id", "PK"), ("account_id", "FK"), ("amount", ""), ("txn_type", ""), ("status", ""), ("timestamp", "")]),
        ("EMPLOYEES (bank_primary.db)", 190, 435, [("employee_id", "PK"), ("full_name", ""), ("department", ""), ("role", ""), ("email", ""), ("status", "")]),
        ("EC_CUSTOMERS (chainguard.db)", 190, 575, [("customer_id", "PK"), ("name", ""), ("email", ""), ("tier", ""), ("status", ""), ("created_at", "")]),
        ("EC_ORDERS (chainguard.db)", 190, 695, [("order_id", "PK"), ("customer_id", "FK"), ("order_date", ""), ("total_amount", ""), ("order_status", "")]),
        ("EC_PRODUCTS (chainguard.db)", 190, 815, [("product_id", "PK"), ("sku", ""), ("name", ""), ("unit_price", ""), ("stock_quantity", ""), ("status", "")]),
        ("EC_ORDER_ITEMS (chainguard.db)", 190, 935, [("item_id", "PK"), ("order_id", "FK"), ("product_id", "FK"), ("quantity", ""), ("unit_price", ""), ("item_total", "")]),
        ("EC_PAYMENTS (chainguard.db)", 190, 1055, [("payment_id", "PK"), ("order_id", "FK"), ("payment_amount", ""), ("payment_status", ""), ("payment_method", "")]),
        ("EC_INVENTORY (chainguard.db)", 190, 1175, [("inventory_id", "PK"), ("product_id", "FK"), ("quantity_available", ""), ("quantity_reserved", ""), ("last_updated", "")]),
        ("EC_SHIPMENTS (chainguard.db)", 190, 1295, [("shipment_id", "PK"), ("order_id", "FK"), ("tracking_number", ""), ("shipment_status", ""), ("shipped_date", "")]),
    ]
    b2 = {}
    for name, x, y, cols in t_defs2:
        b, _ = draw_schema_table(d2, x, y, name, cols, col_w=135, row_h=38)
        b2[name] = b

    # All arrows exit cleanly from the BOTTOM of FK columns and enter the LEFT of PK columns!
    def link_bottom_to_left(child_tbl, fk_col, parent_tbl, pk_col, drop, lane_x, color="#1F2937"):
        bx = b2[child_tbl][fk_col]
        pk = b2[parent_tbl][pk_col]
        sx, sy = (bx[0] + bx[2]) / 2, bx[3]
        px, py = pk[0], (pk[1] + pk[3]) / 2
        draw_arrow_orth(d2, (sx, sy), (px, py), [(sx, sy + drop), (lane_x, sy + drop), (lane_x, py)], color=color)

    link_bottom_to_left("ACCOUNTS (bank_primary.db)", "customer_id", "CUSTOMERS (bank_primary.db)", "customer_id", 12, 130)
    link_bottom_to_left("TRANSACTIONS (bank_primary.db)", "account_id", "ACCOUNTS (bank_primary.db)", "account_id", 12, 100)

    link_bottom_to_left("EC_ORDERS (chainguard.db)", "customer_id", "EC_CUSTOMERS (chainguard.db)", "customer_id", 12, 145, "#4338CA")
    link_bottom_to_left("EC_ORDER_ITEMS (chainguard.db)", "order_id", "EC_ORDERS (chainguard.db)", "order_id", 12, 120, "#4338CA")
    link_bottom_to_left("EC_ORDER_ITEMS (chainguard.db)", "product_id", "EC_PRODUCTS (chainguard.db)", "product_id", 22, 95, "#047857")
    link_bottom_to_left("EC_PAYMENTS (chainguard.db)", "order_id", "EC_ORDERS (chainguard.db)", "order_id", 12, 70, "#4338CA")
    link_bottom_to_left("EC_INVENTORY (chainguard.db)", "product_id", "EC_PRODUCTS (chainguard.db)", "product_id", 12, 50, "#047857")
    link_bottom_to_left("EC_SHIPMENTS (chainguard.db)", "order_id", "EC_ORDERS (chainguard.db)", "order_id", 12, 30, "#4338CA")

    img2.save(OUT_DIR / "ChainGuard_Schema_Diagram_Part2.png", dpi=(300, 300))


if __name__ == "__main__":
    generate_er_system()
    generate_er_domain()
    generate_schema_diagrams()
    print("Generated all ER and Schema diagrams in:", OUT_DIR)
