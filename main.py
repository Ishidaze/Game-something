import asyncio
import pygame
import random
import math
import base64

# Initialize pygame before creating the mixer, display, or fonts.
pygame.init()

# ================= THE EGO: EMBEDDED COMPONENT =================
# The Ego side-boss: AI, phases, telegraphs and geometric placeholder visuals.
# Uses Pygame primitives only; no external textures are required.



def create_ego(width, height):
    """Create The Ego with the existing 500 HP / 75-kill balance."""
    return {
        "name": "THE EGO",
        "rect": pygame.Rect(width // 2 + 220, height // 2 - 23, 46, 46),
        "hp": 500.0,
        "max_hp": 500.0,
        "speed": 105.0,
        "damage": 12,
        "state": "chase",
        "state_timer": 0.0,
        "skill1_cd": 17.0,
        "skill2_cd": 10.0,
        "decision_cd": random.uniform(2.0, 4.0),
        "retreat_timer": 0.0,
        "normal_cd": 0.0,
        "facing": math.pi,
        "dash_direction": (0.0, 0.0),
        "dash_start": (0, 0),
        "dash_hit": False,
        "aim_start": 0.0,
        "aim_end": 0.0,
        "spin_angle": 0.0,
        "spin_direction": 1,
        "spin_count": 0,
        "spin_combo": False,
        "color": ORANGE,
        "phase": 1,
        "phase_notice_timer": 0.0,
        "anim_time": 0.0,
        "trail": [],
        "trail_emit_timer": 0.0,
    }


def start_ego_skill(boss, skill, player):
    """Lock the skill's initial aim so the player can dodge the telegraph."""
    boss["state_timer"] = 0.0
    dx = player.centerx - boss["rect"].centerx
    dy = player.centery - boss["rect"].centery
    length = max(1.0, math.hypot(dx, dy))

    if skill == 1:
        boss["state"] = "skill1_point"
        boss["dash_direction"] = (dx / length, dy / length)
        boss["facing"] = math.atan2(dy, dx)
        boss["dash_hit"] = False
        boss["dash_start"] = boss["rect"].center
    else:
        boss["state"] = "skill2_aim"
        boss["aim_start"] = math.atan2(dy, dx)
        # Keep the original 70-degree telegraph and full 360-degree combo.
        boss["aim_end"] = boss["aim_start"] + math.radians(70)
        boss["facing"] = boss["aim_start"]
        boss["spin_combo"] = random.random() < (1.0 / 3.0)
        boss["spin_count"] = 0
        boss["spin_direction"] = 1


def _best_boss_direction(rect, player, bounds, mode="approach", lookahead=140.0,
                          desired_distance=78.0):
    """Choose a movement direction that makes progress without hugging arena edges.

    A small set of candidate directions is evaluated a short distance ahead.
    This is intentionally lightweight and works well for the rectangular arena.
    """
    dx = player.centerx - rect.centerx
    dy = player.centery - rect.centery
    current_distance = max(1.0, math.hypot(dx, dy))
    base_angle = math.atan2(dy, dx)
    if mode == "retreat":
        base_angle += math.pi

    offsets = (0, -25, 25, -50, 50, -75, 75, -90, 90,
               -105, 105, -120, 120, -135, 135, 180)
    half_w = rect.width / 2
    half_h = rect.height / 2
    safe_margin = 105.0
    best_score = -float("inf")
    best_direction = (math.cos(base_angle), math.sin(base_angle))

    for offset in offsets:
        angle = base_angle + math.radians(offset)
        direction_x = math.cos(angle)
        direction_y = math.sin(angle)
        future_x = rect.centerx + direction_x * lookahead
        future_y = rect.centery + direction_y * lookahead
        future_distance = math.hypot(player.centerx - future_x,
                                     player.centery - future_y)

        edge_clearance = min(
            future_x - bounds.left - half_w,
            bounds.right - future_x - half_w,
            future_y - bounds.top - half_h,
            bounds.bottom - future_y - half_h,
        )
        edge_penalty = max(0.0, safe_margin - edge_clearance) * 2.0
        turn_penalty = abs(offset) * 0.10

        if mode == "retreat":
            distance_change = future_distance - current_distance
            # Prefer creating space, but when a wall blocks a straight retreat,
            # allow a controlled diagonal reposition instead of running into it.
            progress_score = (min(distance_change, 75.0) if distance_change >= 0
                              else distance_change * 1.15)
            score = progress_score - edge_penalty - turn_penalty
        else:
            progress = current_distance - future_distance
            too_close_penalty = max(0.0, desired_distance - future_distance) * 1.55
            score = progress * 1.25 - too_close_penalty - edge_penalty - turn_penalty

        if score > best_score:
            best_score = score
            best_direction = (direction_x, direction_y)

    return best_direction


def update_ego(boss, player, dt, bounds, damage_player, add_text):
    """Advance The Ego AI. Return True when the boss has been defeated."""
    if boss is None:
        return False

    b = boss
    rect = b["rect"]
    b["anim_time"] += dt
    b["skill1_cd"] = max(0.0, b["skill1_cd"] - dt)
    b["skill2_cd"] = max(0.0, b["skill2_cd"] - dt)
    b["decision_cd"] = max(0.0, b["decision_cd"] - dt)
    b["normal_cd"] = max(0.0, b["normal_cd"] - dt)
    b["phase_notice_timer"] = max(0.0, b["phase_notice_timer"] - dt)
    b["state_timer"] += dt

    # Phase II: the boss becomes more assertive at half health.
    # Skill damage and skill cooldowns are intentionally unchanged.
    if b["phase"] == 1 and b["hp"] <= b["max_hp"] * 0.5:
        b["phase"] = 2
        b["speed"] = 132.0
        b["color"] = PHASE_TWO
        b["phase_notice_timer"] = 2.2
        add_text("THE EGO: AWAKENED", rect.x - 45, rect.y - 42, PHASE_TWO)

    # Let visual afterimages fade independently from the AI state.
    b["trail"] = [trail for trail in b["trail"] if trail[2] > 0]
    for trail in b["trail"]:
        trail[2] -= dt
    b["trail_emit_timer"] = max(0.0, b["trail_emit_timer"] - dt)

    dx = player.centerx - rect.centerx
    dy = player.centery - rect.centery
    dist = max(1.0, math.hypot(dx, dy))

    if b["state"] in ("chase", "skill2_combo_move"):
        b["facing"] = math.atan2(dy, dx)

    if b["state"] == "chase":
        if b["retreat_timer"] > 0:
            b["retreat_timer"] = max(0.0, b["retreat_timer"] - dt)
            retreat_direction = _best_boss_direction(
                rect, player, bounds, mode="retreat", lookahead=135.0
            )
            rect.x += round(retreat_direction[0] * 150.0 * dt)
            rect.y += round(retreat_direction[1] * 150.0 * dt)
        else:
            if b["decision_cd"] <= 0:
                available = []
                if b["skill1_cd"] <= 0:
                    available.append(1)
                if b["skill2_cd"] <= 0:
                    available.append(2)
                if available:
                    skill = random.choice(available)
                    start_ego_skill(b, skill, player)
                    if skill == 1:
                        b["skill1_cd"] = 17.0
                    else:
                        b["skill2_cd"] = 10.0
                    # Phase II gets more proactive decisions, but the move cooldowns stay fixed.
                    b["decision_cd"] = random.uniform(2.7, 3.8) if b["phase"] == 2 else random.uniform(3.0, 5.0)

            if b["state"] == "chase":
                if dist > 52:
                    chase_direction = _best_boss_direction(
                        rect, player, bounds, mode="approach", lookahead=120.0,
                        desired_distance=70.0
                    )
                    rect.x += round(chase_direction[0] * b["speed"] * dt)
                    rect.y += round(chase_direction[1] * b["speed"] * dt)
                elif b["normal_cd"] <= 0:
                    if damage_player(b["damage"]):
                        b["retreat_timer"] = random.choice((1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 2.0))
                    b["normal_cd"] = 1.0

    elif b["state"] == "skill1_point":
        # 0.35s visible point/lock-on telegraph.
        if b["state_timer"] >= 0.35:
            b["state"] = "skill1_windup"
            b["state_timer"] = 0.0

    elif b["state"] == "skill1_windup":
        # The sword is pulled back for the full requested ~0.85s.
        if b["state_timer"] >= 0.85:
            b["state"] = "skill1_dash"
            b["state_timer"] = 0.0
            b["dash_start"] = rect.center
            b["trail_emit_timer"] = 0.0

    elif b["state"] == "skill1_dash":
        old_center = rect.center
        vx, vy = b["dash_direction"]
        rect.x += int(vx * 600 * dt)
        rect.y += int(vy * 600 * dt)

        if b["trail_emit_timer"] <= 0:
            b["trail"].append([old_center[0], old_center[1], 0.24])
            b["trail_emit_timer"] = 0.035

        if not b["dash_hit"]:
            hit_dist = _point_segment_distance(
                player.centerx, player.centery,
                old_center[0], old_center[1], rect.centerx, rect.centery
            )
            if hit_dist <= 45:
                damage_player(20, force=True)
                b["dash_hit"] = True

        if b["state_timer"] >= 0.35:
            b["state"] = "chase"
            b["state_timer"] = 0.0

    elif b["state"] == "skill2_aim":
        progress = min(1.0, b["state_timer"] / 1.5)
        b["facing"] = b["aim_start"] + math.radians(70) * progress
        if progress >= 1.0:
            b["state"] = "skill2_spin"
            b["state_timer"] = 0.0
            b["spin_angle"] = b["facing"]
            b["spin_direction"] = 1
            b["trail_emit_timer"] = 0.0

    elif b["state"] in ("skill2_spin", "skill2_combo_spin"):
        b["spin_angle"] += b["spin_direction"] * math.tau * dt / 0.65
        b["facing"] = b["spin_angle"]
        if b["trail_emit_timer"] <= 0:
            tip_x = rect.centerx + math.cos(b["spin_angle"]) * 78
            tip_y = rect.centery + math.sin(b["spin_angle"]) * 78
            b["trail"].append([tip_x, tip_y, 0.20])
            b["trail_emit_timer"] = 0.045

        if b["state_timer"] >= 0.65:
            # Deliberately preserve the high-risk 3-sweep combo and its damage.
            if distance_between(player, rect) <= 83:
                damage_player(17, force=True)
            b["spin_count"] += 1
            if b["spin_combo"] and b["spin_count"] < 3:
                b["state"] = "skill2_combo_move"
                b["state_timer"] = 0.0
                b["spin_direction"] *= -1
            else:
                b["state"] = "chase"
                b["state_timer"] = 0.0

    elif b["state"] == "skill2_combo_move":
        # Each combo step closes most of the gap, but stops just outside the
        # player's body so the next sweep can still be dodged.
        combo_stop_distance = 72.0
        remaining_gap = max(0.0, dist - combo_stop_distance)
        combo_direction = _best_boss_direction(
            rect, player, bounds, mode="approach", lookahead=145.0,
            desired_distance=combo_stop_distance
        )
        travel = min(250.0 * dt, remaining_gap)
        rect.x += round(combo_direction[0] * travel)
        rect.y += round(combo_direction[1] * travel)

        # Keep a readable short advance even when the boss is already close.
        if b["state_timer"] >= 0.90 or (
            dist <= combo_stop_distance + 7.0 and b["state_timer"] >= 0.28
        ):
            b["state"] = "skill2_combo_spin"
            b["state_timer"] = 0.0
            b["spin_angle"] = b["facing"]
            b["trail_emit_timer"] = 0.0

    rect.clamp_ip(bounds)
    return b["hp"] <= 0


def _point_segment_distance(px, py, ax, ay, bx, by):
    abx, aby = bx - ax, by - ay
    denom = abx * abx + aby * aby
    if denom == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * abx + (py - ay) * aby) / denom))
    cx, cy = ax + abx * t, ay + aby * t
    return math.hypot(px - cx, py - cy)


def distance_between(a, b):
    return math.hypot(a.centerx - b.centerx, a.centery - b.centery)


def draw_ego(screen, boss, draw_text):
    """Draw The Ego using geometric placeholder art and clear attack tells."""
    if boss is None:
        return

    b = boss
    rect = b["rect"]
    cx, cy = rect.center
    bob = int(math.sin(b["anim_time"] * 5.0) * 1.5) if b["state"] == "chase" else 0
    center = (cx, cy + bob)
    color = b["color"]

    # Dash / sword-sweep afterimages.
    for tx, ty, life in b["trail"]:
        alpha_ratio = max(0.0, min(1.0, life / 0.24))
        trail_color = tuple(int(c * (0.35 + 0.65 * alpha_ratio)) for c in color)
        pygame.draw.circle(screen, trail_color, (int(tx), int(ty)), max(2, int(7 * alpha_ratio)), 1)

    # Phase II aura.
    if b["phase"] == 2:
        pulse = int(3 * (0.5 + 0.5 * math.sin(b["anim_time"] * 8)))
        pygame.draw.circle(screen, (130, 35, 55), center, 34 + pulse, 2)
        pygame.draw.circle(screen, (255, 110, 125), center, 28 + pulse, 1)

    # Armor silhouette.
    body = pygame.Rect(0, 0, 46, 46)
    body.center = center
    pygame.draw.rect(screen, color, body, border_radius=8)
    pygame.draw.rect(screen, WHITE, body, 2, border_radius=8)
    pygame.draw.rect(screen, (45, 35, 45), (body.x + 8, body.y + 8, 30, 30), 2, border_radius=5)
    pygame.draw.circle(screen, (30, 25, 30), (cx, cy + bob), 11)
    pygame.draw.polygon(screen, YELLOW if b["phase"] == 1 else (255, 225, 235), [
        (cx, cy - 9 + bob), (cx + 8, cy + bob),
        (cx, cy + 9 + bob), (cx - 8, cy + bob)
    ])
    # Eye slit looks toward the current facing direction.
    eye_x = cx + int(math.cos(b["facing"]) * 8)
    eye_y = cy + bob + int(math.sin(b["facing"]) * 8)
    pygame.draw.line(screen, WHITE, (eye_x - 4, eye_y), (eye_x + 4, eye_y), 3)

    # Sword: blade, guard, grip and pommel rotate together.
    angle = b.get("facing", 0.0)
    sword_length = 82
    if b["state"] == "skill1_point":
        sword_length = 92
    elif b["state"] == "skill1_windup":
        angle += math.pi
        sword_length = 62
    elif b["state"] == "skill1_dash":
        sword_length = 108
        angle = math.atan2(b["dash_direction"][1], b["dash_direction"][0])
    elif b["state"] in ("skill2_spin", "skill2_combo_spin"):
        angle = b["spin_angle"]
        sword_length = 88

    ux, uy = math.cos(angle), math.sin(angle)
    px, py = -uy, ux
    base = (cx + ux * 17, cy + uy * 17 + bob)
    tip = (cx + ux * sword_length, cy + uy * sword_length + bob)
    blade_base = (cx + ux * 28, cy + uy * 28 + bob)
    blade_points = [
        (int(blade_base[0] + px * 5), int(blade_base[1] + py * 5)),
        (int(blade_base[0] - px * 5), int(blade_base[1] - py * 5)),
        (int(tip[0]), int(tip[1])),
    ]
    pygame.draw.polygon(screen, (190, 215, 235), blade_points)
    pygame.draw.line(screen, WHITE, (int(base[0]), int(base[1])), (int(tip[0]), int(tip[1])), 2)
    guard_center = (cx + ux * 23, cy + uy * 23 + bob)
    pygame.draw.line(screen, YELLOW,
                     (int(guard_center[0] + px * 9), int(guard_center[1] + py * 9)),
                     (int(guard_center[0] - px * 9), int(guard_center[1] - py * 9)), 4)
    grip_start = (cx - ux * 8, cy - uy * 8 + bob)
    pygame.draw.line(screen, (105, 65, 45), (int(grip_start[0]), int(grip_start[1])),
                     (int(base[0]), int(base[1])), 5)
    pygame.draw.circle(screen, YELLOW, (int(tip[0]), int(tip[1])), 3)

    # Skill telegraphs: use different colors/shapes so each move is readable.
    if b["state"] == "skill1_point":
        end = (int(cx + ux * 245), int(cy + uy * 245))
        pygame.draw.line(screen, (255, 105, 105), center, end, 2)
        pygame.draw.circle(screen, (255, 105, 105), end, 8, 1)
        draw_text("THRUST", cx - 28, cy - 42, (255, 145, 145))
    elif b["state"] == "skill1_windup":
        pygame.draw.circle(screen, ORANGE, center, 32, 2)
        back_x = int(cx - b["dash_direction"][0] * 82)
        back_y = int(cy - b["dash_direction"][1] * 82)
        pygame.draw.line(screen, ORANGE, center, (back_x, back_y), 3)
    elif b["state"] == "skill1_dash":
        tail = (cx - int(b["dash_direction"][0] * 82),
                cy - int(b["dash_direction"][1] * 82))
        pygame.draw.line(screen, ORANGE, center, tail, 6)
    elif b["state"] == "skill2_aim":
        pygame.draw.circle(screen, (255, 170, 80), center, 92, 2)
        start = b["aim_start"]
        end = b["aim_end"]
        pygame.draw.line(screen, (255, 170, 80), center,
                         (int(cx + math.cos(start) * 92), int(cy + math.sin(start) * 92)), 2)
        pygame.draw.line(screen, (255, 235, 150), center,
                         (int(cx + math.cos(end) * 92), int(cy + math.sin(end) * 92)), 2)
        draw_text("SPIN", cx - 18, cy - 58, (255, 190, 110))
    elif b["state"] in ("skill2_spin", "skill2_combo_spin"):
        pygame.draw.circle(screen, (255, 155, 75), center, 83, 2)

    # Center the boss bar and derive its numbers from the boss data.
    bar_w, bar_h = 420, 18
    bar_x, bar_y = (screen.get_width() - bar_w) // 2, 20
    pygame.draw.rect(screen, RED, (bar_x, bar_y, bar_w, bar_h))
    hp_ratio = max(0.0, min(1.0, b["hp"] / b["max_hp"])) if b["max_hp"] else 0.0
    hp_width = int(bar_w * hp_ratio)
    pygame.draw.rect(screen, GREEN, (bar_x, bar_y, hp_width, bar_h))
    pygame.draw.rect(screen, WHITE, (bar_x, bar_y, bar_w, bar_h), 2)
    label = f'THE EGO  {max(0, int(b["hp"]))}/{int(b["max_hp"])}'
    draw_text(label, bar_x + 8, 43, WHITE)
    if b["phase"] == 2:
        draw_text("PHASE II - AWAKENED", bar_x + 8, 63, PHASE_TWO)
    if b["phase_notice_timer"] > 0:
        draw_text("THE EGO AWAKENS", bar_x + 8, 88, PHASE_TWO)

# ================= END THE EGO COMPONENT =================


# ================= ADDITIONAL SIDE BOSSES =================
BOSS_POOL = ["THE EGO", "WEMMBU", "LORD DOLDEMORT"]

# Exact emerald laser palette for Lord Doldemort
DOLDEMORT_BEAM_CORE = (232, 255, 240)   # #E8FFF0
DOLDEMORT_BEAM_MAIN = (30, 242, 104)    # #1EF268
DOLDEMORT_BEAM_ARC = (0, 168, 89)       # #00A859


def create_special_boss(name):
    if name == "THE EGO":
        return create_ego(WIDTH, HEIGHT)
    if name == "WEMMBU":
        return {
            "name": "WEMMBU",
            "rect": pygame.Rect(WIDTH // 2 + 210, HEIGHT // 2 - 24, 48, 48),
            "hp": 500.0,
            "max_hp": 500.0,
            "speed": 122.0,
            "color": (230, 185, 65),
            "state": "chase",
            "timer": 0.0,
            "phase": 1,
            "revived": False,
            "phase_flash": 0.0,
            "anim": 0.0,
            "facing": math.pi,
            "normal_cd": 1.0,
            "combo_step": 0,
            "combo_gap": 0.0,
            "skill1_cd": 6.0,
            "skill2_cd": 10.0,
            "passive_timer": 0.0,
            "reposition_start": (0, 0),
            "reposition_target": (0, 0),
            "jump_start": (0, 0),
            "jump_target": (0, 0),
            "is_combo_slam": False,
            "combo_count": 0,
            "jump_hit_done": False,
            "white_orbs": [],
            "white_bursts": [],
            "tnt_bombs": [],
            "tnt_explosions": [],
        }
    # LORD DOLDEMORT
    return {
        "name": "LORD DOLDEMORT",
        "rect": pygame.Rect(WIDTH // 2 + 210, HEIGHT // 2 - 25, 50, 50),
        "hp": 650.0,
        "max_hp": 650.0,
        "speed": 96.0,
        "color": (90, 210, 105),
        "state": "chase",
        "timer": 0.0,
        "facing": math.pi,
        "phase": 1,
        "anim": 0.0,
        "avada_cd": 12.0,
        "nprma_cd": 7.0,
        "avada_angle": math.pi,
        "avada_hit_done": False,
        "nprma_chain_count": 0,
        "nprma_flick_dir": 1,
        "nprma_bolts": [],
        "teleport_origin": None,
        "teleport_target": None,
        "teleport_warn_timer": 0.0,
        "stun_timer": 0.0,
    }


def start_spell_clash():
    global spell_clash
    if (
        selected_class == "Wizard"
        and boss
        and boss.get("name") == "LORD DOLDEMORT"
        and boss.get("state") in ("avada_charge", "avada_beam")
    ):
        spell_clash = {"player": 0.0, "time": 0.0, "last_tap": -1.0}
        boss["state"] = "spell_clash"
        boss["timer"] = 0.0
        add_text("SPELL CLASH! TAP SPACE!", WIDTH // 2 - 125, HEIGHT // 2 - 90, ORANGE)
        return True
    return False


def _nearest_enemy_rect(origin_x, origin_y):
    targets = []
    if boss is not None and not _is_boss_invulnerable():
        targets.append(boss["rect"])
    for m in monsters:
        targets.append(m["rect"])
    if not targets:
        return None
    return min(targets, key=lambda r: math.hypot(r.centerx - origin_x, r.centery - origin_y))


def _is_boss_invulnerable():
    if boss is None:
        return False
    if boss.get("name") == "LORD DOLDEMORT" and boss.get("state") in ("avada_charge", "avada_beam"):
        return True
    if boss.get("name") == "WEMMBU" and boss.get("state") in ("jump_up", "jump_hover", "revive_burst"):
        return True
    return False


def _trace_spherecast_waypoints(start_x, start_y, dir_x, dir_y, total_travel, min_x, max_x, min_y, max_y):
    """Trace an exact constant-speed SphereCast ray with 100% elastic wall reflections."""
    px, py = float(start_x), float(start_y)
    vx, vy = float(dir_x), float(dir_y)
    waypoints = [(px, py)]
    bounce_points = []
    remaining = float(total_travel)
    eps = 1e-7

    for _ in range(16):
        if remaining <= eps:
            break
        tx = float("inf")
        ty = float("inf")
        if vx > eps:
            tx = (max_x - px) / vx
        elif vx < -eps:
            tx = (min_x - px) / vx
        if vy > eps:
            ty = (max_y - py) / vy
        elif vy < -eps:
            ty = (min_y - py) / vy

        t_wall = min(tx, ty)
        if remaining <= t_wall + eps:
            px += vx * remaining
            py += vy * remaining
            waypoints.append((px, py))
            break

        px += vx * t_wall
        py += vy * t_wall
        waypoints.append((px, py))
        bounce_points.append((px, py))
        remaining -= t_wall

        # Law of reflection: angle of incidence == angle of reflection, 100% energy preserved
        if abs(tx - ty) <= 1e-6:
            vx = -vx
            vy = -vy
        elif tx < ty:
            vx = -vx
        else:
            vy = -vy

    return waypoints, bounce_points


def _compute_image_source_waypoints(
    start_x,
    start_y,
    target_x,
    target_y,
    radius=8.0,
    min_bounces=0,
    max_bounces=3,
    preferred_pair=None,
    overshoot=42.0,
):
    """Compute guaranteed-hit reflection waypoints via the Image Source Method + SphereCast."""
    margin = 14.0
    min_x = margin + float(radius)
    max_x = float(WIDTH) - margin - float(radius)
    min_y = margin + float(radius)
    max_y = float(HEIGHT) - margin - float(radius)
    wa = max(10.0, max_x - min_x)
    ha = max(10.0, max_y - min_y)

    sx = max(min_x, min(max_x, float(start_x)))
    sy = max(min_y, min(max_y, float(start_y)))
    tx = max(min_x, min(max_x, float(target_x)))
    ty = max(min_y, min(max_y, float(target_y)))

    ut = tx - min_x
    vt = ty - min_y

    def unfolded_point(kx, ky):
        ix = min_x + kx * wa + (ut if (kx % 2 == 0) else (wa - ut))
        iy = min_y + ky * ha + (vt if (ky % 2 == 0) else (ha - vt))
        return ix, iy

    candidates = []
    for kx in range(-max_bounces, max_bounces + 1):
        for ky in range(-max_bounces, max_bounces + 1):
            bounces = abs(kx) + abs(ky)
            if bounces < min_bounces or bounces > max_bounces:
                continue
            ix, iy = unfolded_point(kx, ky)
            dist = math.hypot(ix - sx, iy - sy)
            if dist < 1.0:
                continue
            candidates.append((dist, bounces, kx, ky, ix, iy))

    chosen = None
    if preferred_pair is not None:
        pkx, pky = preferred_pair
        ix, iy = unfolded_point(pkx, pky)
        dist = math.hypot(ix - sx, iy - sy)
        if dist >= 1.0:
            chosen = (dist, abs(pkx) + abs(pky), pkx, pky, ix, iy)

    if chosen is None:
        if candidates:
            # Deterministic shortest valid mirror path (no randomness)
            candidates.sort(key=lambda item: (item[0], item[1], item[2], item[3]))
            chosen = candidates[0]
        else:
            dist = max(1.0, math.hypot(tx - sx, ty - sy))
            chosen = (dist, 0, 0, 0, tx, ty)

    dist, _, _, _, ix, iy = chosen
    vx = (ix - sx) / dist
    vy = (iy - sy) / dist
    waypoints, bounce_points = _trace_spherecast_waypoints(
        sx, sy, vx, vy, dist + overshoot, min_x, max_x, min_y, max_y
    )
    return waypoints, bounce_points


def _spawn_vulleye_ultimate_wave(wave_index):
    origin_x, origin_y = float(player.centerx), float(player.centery)
    target = _nearest_enemy_rect(origin_x, origin_y)
    if target is not None:
        tx, ty = float(target.centerx), float(target.centery)
    else:
        tx = origin_x + math.cos(last_move_angle) * 320.0
        ty = origin_y + math.sin(last_move_angle) * 320.0

    side_x = 1 if origin_x >= WIDTH * 0.5 else -1
    side_y = 1 if origin_y >= HEIGHT * 0.5 else -1
    mirror_pairs = [(0, 0), (side_x, 0), (0, side_y)]
    per_knife_damage = (250.0 / 9.0) * (1.0 + damage_bonus)

    for pair in mirror_pairs:
        waypoints, _ = _compute_image_source_waypoints(
            origin_x,
            origin_y,
            tx,
            ty,
            radius=9.0,
            min_bounces=abs(pair[0]) + abs(pair[1]),
            max_bounces=2,
            preferred_pair=pair,
            overshoot=45.0,
        )
        init_ang = math.atan2(waypoints[1][1] - waypoints[0][1], waypoints[1][0] - waypoints[0][0]) if len(waypoints) > 1 else last_move_angle
        projectiles.append({
            "kind": "vulleye_ult",
            "x": waypoints[0][0],
            "y": waypoints[0][1],
            "vx": math.cos(init_ang),
            "vy": math.sin(init_ang),
            "speed": 680.0,
            "damage": per_knife_damage,
            "radius": 9,
            "waypoints": waypoints[1:],
            "life": 3.5,
            "persist_until_hit": True,  # ไม่หายจนกว่าจะชนศัตรู
            "hit_ids": set(),
            "color": (255, 210, 75),
            "shape": "ult_knife",
            "angle": init_ang,
            "spin": 0.0,
        })


def trigger_class_skill(slot):
    """Trigger class skills: UP, DOWN, RIGHT."""
    global knight_parry_timer, knight_parry_cd, knight_parry_triggered, knight_shield_cd
    global vulleye_s1_cd, vulleye_s2_cd, vulleye_ult_cd, vulleye_s12_uses, vulleye_ult_unlocked
    global vulleye_ult_waves_left, vulleye_ult_wave_timer
    global assassin_invis_timer, assassin_skill_cd, assassin_shadow_cd
    global assassin_shadow_active, assassin_shadow_sink_timer, assassin_shadow_timer, assassin_shadows, assassin_shadow_boss
    global wizard_skill_cd

    if player_hitstun > 0 or healing_active or spell_clash is not None:
        return

    if selected_class == "Knight":
        if slot == "up":
            if knight_parry_cd > 0 or knight_parry_timer > 0:
                return
            knight_parry_timer = 1.5
            knight_parry_cd = 17.0
            knight_parry_triggered = False
            add_text("PARRY STANCE (1.5s)", player.x - 25, player.y - 26, (185, 225, 255))
        elif slot == "down":
            if knight_shield_cd > 0:
                return
            knight_shield_cd = 12.0
            dx, dy = math.cos(last_move_angle), math.sin(last_move_angle)
            player.x += int(dx * 42)
            player.y += int(dy * 42)
            player.clamp_ip(screen.get_rect())
            class_skill_effects.append({"type": "knight_shield_bash", "x": player.centerx, "y": player.centery, "life": 0.35, "angle": last_move_angle})
            for m in monsters[:]:
                if distance(player, m["rect"]) <= 78:
                    m["hp"] -= 20 * (1.0 + damage_bonus)
                    apply_poise(m, 72.0)
                    m["stun_timer"] = max(m.get("stun_timer", 0.0), 0.75)
                    if m["hp"] <= 0:
                        monsters.remove(m)
                        register_kill(m["rect"].x, m["rect"].y)
            if boss is not None and distance(player, boss["rect"]) <= 88:
                boss_damage(20 * (1.0 + damage_bonus), poise_amount=82.0)
                boss["stun_timer"] = max(boss.get("stun_timer", 0.0), 0.55)
            add_text("SHIELD BASH!", player.x - 20, player.y - 26, (175, 220, 255))

    elif selected_class == "Vulleye":
        if slot == "up":
            if vulleye_s1_cd > 0:
                return
            vulleye_s1_cd = 16.0
            target = _nearest_enemy_rect(player.centerx, player.centery)
            if target is not None:
                tx, ty = float(target.centerx), float(target.centery)
            else:
                tx = player.centerx + math.cos(last_move_angle) * 420.0
                ty = player.centery + math.sin(last_move_angle) * 420.0
            waypoints, _ = _compute_image_source_waypoints(
                player.centerx, player.centery, tx, ty, radius=7.0, min_bounces=1, max_bounces=3, overshoot=80.0
            )
            init_ang = math.atan2(waypoints[1][1] - waypoints[0][1], waypoints[1][0] - waypoints[0][0]) if len(waypoints) > 1 else last_move_angle
            hit_count = random.randint(1, 3)
            projectiles.append({
                "kind": "vulleye_sniper", "x": waypoints[0][0], "y": waypoints[0][1],
                "vx": math.cos(init_ang), "vy": math.sin(init_ang), "speed": 980.0,
                "damage": 50.0 * (1.0 + damage_bonus), "radius": 7,
                "waypoints": waypoints[1:], "life": 2.2, "persist_until_hit": True,
                "hits_left": hit_count, "hit_cooldowns": {}, "hit_ids": set(),
                "color": (120, 245, 165), "shape": "sniper_knife", "angle": init_ang, "spin": 0.0,
            })
            vulleye_s12_uses += 1
            if not vulleye_ult_unlocked and vulleye_s12_uses >= 12:
                vulleye_ult_unlocked = True
                add_text("ULTIMATE UNLOCKED!", player.x - 35, player.y - 44, YELLOW)
            else:
                add_text(f"SNIPER KNIFE ({hit_count} HITS)!", player.x - 25, player.y - 24, (120, 245, 165))

        elif slot == "down":
            if vulleye_s2_cd > 0:
                return
            vulleye_s2_cd = 10.0
            target = _nearest_enemy_rect(player.centerx, player.centery)
            if target is not None:
                tx, ty = float(target.centerx), float(target.centery)
            else:
                tx = player.centerx + math.cos(last_move_angle) * 320.0
                ty = player.centery + math.sin(last_move_angle) * 320.0
            waypoints, _ = _compute_image_source_waypoints(
                player.centerx, player.centery, tx, ty, radius=10.0, min_bounces=1, max_bounces=3, overshoot=45.0
            )
            init_ang = math.atan2(waypoints[1][1] - waypoints[0][1], waypoints[1][0] - waypoints[0][0]) if len(waypoints) > 1 else last_move_angle
            projectiles.append({
                "kind": "vulleye_anything", "x": waypoints[0][0], "y": waypoints[0][1],
                "vx": math.cos(init_ang), "vy": math.sin(init_ang), "speed": 520.0,
                "damage": 0.0, "slow": 5.0, "radius": 10, "waypoints": waypoints[1:],
                "life": 4.5, "persist_until_hit": True, "hit_ids": set(),
                "color": (110, 205, 255), "shape": "ricochet_knife", "angle": init_ang, "spin": 0.0,
            })
            vulleye_s12_uses += 1
            if not vulleye_ult_unlocked and vulleye_s12_uses >= 12:
                vulleye_ult_unlocked = True
                add_text("ULTIMATE UNLOCKED!", player.x - 35, player.y - 44, YELLOW)
            else:
                add_text("SLOW KNIFE (5s)!", player.x - 15, player.y - 24, (110, 205, 255))

        elif slot == "right":
            if not vulleye_ult_unlocked:
                add_text(f"LOCKED ({vulleye_s12_uses}/12)", player.x - 20, player.y - 24, ORANGE)
                return
            if vulleye_ult_cd > 0:
                return
            vulleye_ult_cd = 130.0
            vulleye_ult_waves_left = 2
            vulleye_ult_wave_timer = 0.22
            _spawn_vulleye_ultimate_wave(0)
            add_text("BLADE STORM!", player.x - 20, player.y - 26, YELLOW)

    elif selected_class == "Assassin":
        if slot == "right":
            if assassin_skill_cd > 0 or assassin_invis_timer > 0:
                return
            assassin_invis_timer = 4.0
            add_text("INVISIBLE (4s)", player.x - 18, player.y - 24, (215, 130, 240))
        elif slot == "down":
            if assassin_shadow_cd > 0 or assassin_shadow_active:
                return
            assassin_shadow_active = True
            assassin_shadow_sink_timer = 0.55
            assassin_shadow_timer = 15.0
            assassin_shadows = []
            assassin_shadow_boss = None
            add_text("SHADOW SPLIT!", player.x - 22, player.y - 26, (165, 130, 210))

    elif selected_class == "Wizard":
        if slot == "right":
            if boss is not None and boss.get("name") == "LORD DOLDEMORT" and boss.get("state") in ("avada_charge", "avada_beam"):
                start_spell_clash()
                return
            if wizard_skill_cd > 0:
                return
            wizard_skill_cd = 10.0
            if boss is not None and not _is_boss_invulnerable():
                boss_damage(18, poise_amount=3.0 if boss.get("name") == "LORD DOLDEMORT" else 8.0)
                boss["stun_timer"] = max(boss.get("stun_timer", 0.0), 0.55)
            for weapon_idx, m in enumerate(monsters):
                m["disarmed_timer"] = 4.5
                m["disarm_angle"] = math.atan2(m["rect"].centery - player.centery, m["rect"].centerx - player.centerx)
                # Pull each monster's weapon into an orbit close to the Wizard.
                orbit = weapon_idx * (math.tau / max(1, len(monsters)))
                weapon_radius = 42.0 + (len(monsters) % 3) * 8.0
                m["disarm_piece"] = (
                    max(18, min(WIDTH - 18, player.centerx + math.cos(orbit) * weapon_radius)),
                    max(18, min(HEIGHT - 18, player.centery + math.sin(orbit) * weapon_radius)),
                )
                m["disarm_weapon_angle"] = orbit + math.pi / 2
                m["confused_timer"] = 4.5
                apply_poise(m, 8.0)
            class_skill_effects.append({"type": "expelliarmus", "x": player.centerx, "y": player.centery, "life": 0.45})
            add_text("EXPELLIARMUS!", player.x - 20, player.y - 24, ORANGE)


def update_projectiles(dt):
    single_hit_kinds = ("vulleye_normal", "vulleye_anything", "vulleye_ult")
    margin = 14.0

    for proj in projectiles[:]:
        persist = proj.get("persist_until_hit", False)
        if not persist:
            proj["life"] -= dt
            if proj["life"] <= 0:
                projectiles.remove(proj)
                continue

        # อัปเดตคูลดาวน์การชนซ้ำสำหรับมีด Sniper (กันชนตัวเดิม 3 ฮิตติดในเสี้ยววินาทีเดียว)
        if "hit_cooldowns" in proj:
            for k in list(proj["hit_cooldowns"].keys()):
                proj["hit_cooldowns"][k] -= dt
                if proj["hit_cooldowns"][k] <= 0:
                    del proj["hit_cooldowns"][k]

        min_x = margin + float(proj["radius"])
        max_x = float(WIDTH) - margin - float(proj["radius"])
        min_y = margin + float(proj["radius"])
        max_y = float(HEIGHT) - margin - float(proj["radius"])

        if "waypoints" in proj and proj["waypoints"]:
            tx, ty = proj["waypoints"][0]
            dx = tx - proj["x"]
            dy = ty - proj["y"]
            dist = math.hypot(dx, dy)
            if dist > 1e-4:
                proj["vx"] = dx / dist
                proj["vy"] = dy / dist
                proj["angle"] = math.atan2(dy, dx)
            step = proj["speed"] * dt
            if dist <= step or dist < 1e-4:
                proj["x"], proj["y"] = tx, ty
                proj["waypoints"].pop(0)
                if proj["waypoints"] or persist:
                    class_skill_effects.append({
                        "type": "ricochet_spark",
                        "x": int(tx),
                        "y": int(ty),
                        "life": 0.22,
                    })
            else:
                proj["x"] += proj["vx"] * step
                proj["y"] += proj["vy"] * step
        else:
            if "waypoints" in proj and not proj["waypoints"] and not persist:
                projectiles.remove(proj)
                continue

            # วิ่งต่อเนื่อง + สะท้อนขอบสนามไม่รู้จบจนกว่าจะชนศัตรู (สำหรับสกิล Vulleye)
            vx = proj.get("vx", math.cos(proj.get("angle", 0.0)))
            vy = proj.get("vy", math.sin(proj.get("angle", 0.0)))
            proj["x"] += vx * proj["speed"] * dt
            proj["y"] += vy * proj["speed"] * dt

            if persist:
                bounced = False
                if proj["x"] <= min_x:
                    proj["x"] = min_x
                    vx = abs(vx)
                    bounced = True
                elif proj["x"] >= max_x:
                    proj["x"] = max_x
                    vx = -abs(vx)
                    bounced = True

                if proj["y"] <= min_y:
                    proj["y"] = min_y
                    vy = abs(vy)
                    bounced = True
                elif proj["y"] >= max_y:
                    proj["y"] = max_y
                    vy = -abs(vy)
                    bounced = True

                proj["vx"], proj["vy"] = vx, vy
                proj["angle"] = math.atan2(vy, vx)
                if bounced:
                    class_skill_effects.append({
                        "type": "ricochet_spark",
                        "x": int(proj["x"]),
                        "y": int(proj["y"]),
                        "life": 0.22,
                    })
            else:
                proj["angle"] = math.atan2(vy, vx)
                if not (0 <= proj["x"] <= WIDTH and 0 <= proj["y"] <= HEIGHT):
                    projectiles.remove(proj)
                    continue

        if proj.get("shape") in ("ricochet_knife", "sniper_knife"):
            proj["spin"] = proj.get("spin", 0.0) + 18.0 * dt

        hit_box = pygame.Rect(
            int(proj["x"] - proj["radius"]),
            int(proj["y"] - proj["radius"]),
            proj["radius"] * 2,
            proj["radius"] * 2,
        )
        kind = proj["kind"]

        def _handle_sniper_bounce(target_rect):
            """สะท้อนมีด Sniper ออกจากศัตรูที่ชน และเช็กว่าครบ 3 ฮิตหรือยัง"""
            proj["hits_left"] = proj.get("hits_left", 1) - 1
            class_skill_effects.append({
                "type": "ricochet_spark",
                "x": int(proj["x"]),
                "y": int(proj["y"]),
                "life": 0.22,
            })
            if proj["hits_left"] <= 0:
                if proj in projectiles:
                    projectiles.remove(proj)
                return True  # ลบโปรเจกไทล์แล้ว

            # ยกเลิก waypoints เดิมแล้วให้สะท้อนเด้งออกจากตัวศัตรู (หรือเด้งหาเป้าหมายอื่น)
            proj["waypoints"] = []
            nx = proj["x"] - target_rect.centerx
            ny = proj["y"] - target_rect.centery
            nlen = math.hypot(nx, ny)
            if nlen > 1e-4:
                nx, ny = nx / nlen, ny / nlen
            else:
                nx, ny = -proj.get("vx", 1.0), -proj.get("vy", 0.0)
            # เฉียงมุมสะท้อนเล็กน้อยเพื่อให้เด้งชิ่งกำแพงได้สวยงาม
            bounce_ang = math.atan2(ny, nx) + random.uniform(-0.35, 0.35)
            proj["vx"] = math.cos(bounce_ang)
            proj["vy"] = math.sin(bounce_ang)
            proj["angle"] = bounce_ang
            return False

        # 1. เช็กชนบอส
        if boss is not None and not _is_boss_invulnerable() and hit_box.colliderect(boss["rect"]):
            if kind == "vulleye_sniper":
                if "boss" not in proj["hit_cooldowns"]:
                    proj["hit_cooldowns"]["boss"] = 0.22
                    critical = random.random() < (crit_chance / 100.0)
                    dmg = proj["damage"] * (1.5 if critical else 1.0)
                    if critical:
                        trigger_critical(boss["rect"].centerx, boss["rect"].centery)
                        add_text("CRITICAL!", boss["rect"].x, boss["rect"].y - 42, YELLOW)
                    boss_damage(dmg)
                    if _handle_sniper_bounce(boss["rect"]):
                        continue
            elif "boss" not in proj["hit_ids"]:
                proj["hit_ids"].add("boss")
                critical = random.random() < (crit_chance / 100.0)
                dmg = proj["damage"] * (1.5 if critical else 1.0)
                if critical:
                    trigger_critical(boss["rect"].centerx, boss["rect"].centery)
                    add_text("CRITICAL!", boss["rect"].x, boss["rect"].y - 42, YELLOW)
                if dmg > 0:
                    boss_damage(dmg)
                if proj.get("slow", 0) > 0:
                    boss["slow_timer"] = max(boss.get("slow_timer", 0.0), proj["slow"])
                    add_text("SLOWED 5s!", boss["rect"].x, boss["rect"].y - 58, (110, 205, 255))
                if proj.get("stun", 0) > 0:
                    boss["stun_timer"] = max(boss.get("stun_timer", 0.0), proj["stun"])
                if kind in single_hit_kinds:
                    if proj in projectiles:
                        projectiles.remove(proj)
                    continue

        # 2. เช็กชนมอนสเตอร์ทั่วไป
        hit_any_monster = False
        removed_proj = False
        for m in monsters[:]:
            mid = id(m)
            if kind == "vulleye_sniper":
                if mid in proj["hit_cooldowns"]:
                    continue
            else:
                if mid in proj["hit_ids"]:
                    continue

            if hit_box.colliderect(m["rect"]):
                if kind == "vulleye_sniper":
                    proj["hit_cooldowns"][mid] = 0.22
                else:
                    proj["hit_ids"].add(mid)

                hit_any_monster = True
                critical = random.random() < (crit_chance / 100.0)
                dmg = proj["damage"] * (1.5 if critical else 1.0)
                m["hp"] -= dmg
                if proj.get("slow", 0) > 0:
                    m["slow_timer"] = max(m.get("slow_timer", 0.0), proj["slow"])
                    add_text("SLOWED 5s!", m["rect"].x, m["rect"].y - 28, (110, 205, 255))
                apply_poise(m, 7.0 if kind.startswith("vulleye") else player_poise_power())
                if critical:
                    trigger_critical(m["rect"].centerx, m["rect"].centery)
                    add_text("CRITICAL!", m["rect"].x, m["rect"].y - 25, YELLOW)
                if dmg > 0:
                    add_text(int(dmg), m["rect"].x, m["rect"].y, YELLOW if critical else WHITE)
                if proj.get("stun", 0) > 0:
                    m["stun_timer"] = max(m.get("stun_timer", 0.0), proj["stun"])
                if m["hp"] <= 0:
                    monsters.remove(m)
                    register_kill(m["rect"].x, m["rect"].y)
                    if mode == BOSS:
                        break

                if kind == "vulleye_sniper":
                    removed_proj = _handle_sniper_bounce(m["rect"])
                    break
                if kind in single_hit_kinds:
                    break

        if not removed_proj and hit_any_monster and kind in single_hit_kinds:
            if proj in projectiles:
                projectiles.remove(proj)


def _choose_wemmbu_reposition():
    """Pick a point at a noticeable distance from the player inside the arena."""
    desired_dist = 290.0
    best = (WIDTH // 2, HEIGHT // 2)
    best_score = -1e9
    for idx in range(16):
        ang = (math.tau * idx) / 16.0
        cx = max(65, min(WIDTH - 65, int(player.centerx + math.cos(ang) * desired_dist)))
        cy = max(85, min(HEIGHT - 65, int(player.centery + math.sin(ang) * desired_dist)))
        d = math.hypot(cx - player.centerx, cy - player.centery)
        score = -abs(d - desired_dist)
        if score > best_score:
            best_score = score
            best = (cx, cy)
    return best


def _update_wemmbu(dt):
    global player_slow_timer
    b = boss
    r = b["rect"]
    b["timer"] += dt
    b["anim"] += dt
    b["normal_cd"] = max(0.0, b["normal_cd"] - dt)
    b["skill1_cd"] = max(0.0, b["skill1_cd"] - dt)
    b["skill2_cd"] = max(0.0, b["skill2_cd"] - dt)
    b["passive_timer"] += dt
    b["phase_flash"] = max(0.0, b["phase_flash"] - dt)

    if b.get("stun_timer", 0.0) > 0:
        b["stun_timer"] = max(0.0, b["stun_timer"] - dt)
        return

    # Death & Rebirth transition into Phase 2 (Gold-Green explosion -> Purple body + Crown)
    if b["hp"] <= 0 and not b["revived"]:
        b["revived"] = True
        b["phase"] = 2
        b["max_hp"] = 500.0
        b["hp"] = 500.0
        b["speed"] = 144.0
        b["phase_flash"] = 1.25
        b["state"] = "revive_burst"
        b["timer"] = 0.0
        b["skill1_cd"] = min(b["skill1_cd"], 4.0)
        b["tnt_bombs"].clear()
        b["white_orbs"].clear()
        play_boss_sound("wemmbu_revive")
        add_text("WEMMBU REBORN - PHASE II!", r.x - 65, r.y - 48, YELLOW)
        return

    if b["state"] == "revive_burst":
        if b["timer"] >= 1.25:
            b["state"] = "chase"
            b["timer"] = 0.0
        return

    if b["passive_timer"] >= 30.0:
        b["passive_timer"] = 0.0
        if random.random() < 0.45 and assassin_invis_timer <= 0:
            dx = player.centerx - r.centerx
            dy = player.centery - r.centery
            dist = max(1.0, math.hypot(dx, dy))
            b["white_orbs"].append({
                "x": float(r.centerx),
                "y": float(r.centery),
                "vx": dx / dist,
                "vy": dy / dist,
                "speed": 310.0,
                "life": 4.0,
            })
            add_text("GRAVITY ORB!", r.x - 15, r.y - 28, WHITE)

    for orb in b["white_orbs"][:]:
        orb["life"] -= dt
        dx = player.centerx - orb["x"]
        dy = player.centery - orb["y"]
        dist = math.hypot(dx, dy)
        if dist > 1.0:
            orb["vx"], orb["vy"] = dx / dist, dy / dist
        orb["x"] += orb["vx"] * orb["speed"] * dt
        orb["y"] += orb["vy"] * orb["speed"] * dt
        if dist <= 26.0 or orb["life"] <= 0:
            if dist <= 34.0:
                b["white_bursts"].append({
                    "x": float(player.centerx),
                    "y": float(player.centery),
                    "timer": 0.0,
                })
                pull_dx = r.centerx - player.centerx
                pull_dy = r.centery - player.centery
                pull_len = max(1.0, math.hypot(pull_dx, pull_dy))
                pull_dist = min(145.0, max(55.0, pull_len * 0.45))
                player.x += int(pull_dx / pull_len * pull_dist)
                player.y += int(pull_dy / pull_len * pull_dist)
                player.clamp_ip(screen.get_rect())
                add_text("PULLED!", player.x - 10, player.y - 24, WHITE)
            b["white_orbs"].remove(orb)

    for burst in b["white_bursts"][:]:
        burst["timer"] += dt
        if burst["timer"] >= 1.30:
            b["white_bursts"].remove(burst)

    blast_radius = int(player.width * 1.5)
    obsc_exploded_this_frame = False
    for bomb in b["tnt_bombs"][:]:
        bomb["timer"] += dt
        if bomb["timer"] >= 2.25:
            if not obsc_exploded_this_frame:
                play_boss_sound("wemmbu_obsc_explode")
                obsc_exploded_this_frame = True
            b["tnt_explosions"].append({"x": bomb["x"], "y": bomb["y"], "timer": 0.32, "radius": blast_radius})
            if math.hypot(player.centerx - bomb["x"], player.centery - bomb["y"]) <= blast_radius + player.width * 0.4:
                damage_player(60, force=True, attacker=b)
            b["tnt_bombs"].remove(bomb)

    for exp in b["tnt_explosions"][:]:
        exp["timer"] -= dt
        if exp["timer"] <= 0:
            b["tnt_explosions"].remove(exp)

    dx = player.centerx - r.centerx
    dy = player.centery - r.centery
    dist = max(1.0, math.hypot(dx, dy))
    b["facing"] = math.atan2(dy, dx)
    melee_range = player.width * 1.5

    if b["state"] == "chase":
        if b["skill1_cd"] <= 0 and assassin_invis_timer <= 0:
            b["skill1_cd"] = 9.0 if b["phase"] == 2 else 12.0
            b["reposition_start"] = r.center
            target = _choose_wemmbu_reposition()
            sx, sy = r.center
            tx, ty = target
            # Closed right-triangle route: A -> B -> C -> A, all continuously traversed.
            corner_b = (tx, sy)
            corner_c = (tx, ty)
            b["triangle_points"] = [corner_b, corner_c, (sx, sy)]
            b["triangle_index"] = 0
            b["triangle_segment_start"] = (sx, sy)
            b["reposition_target"] = corner_b
            b["state"] = "jump_reposition"
            b["timer"] = 0.0
            b["is_combo_slam"] = False
            b["combo_count"] = 0
            add_text("WINDCHART + MACE!", r.x - 35, r.y - 30, ORANGE)
            return

        if b["skill2_cd"] <= 0 and assassin_invis_timer <= 0:
            b["skill2_cd"] = 18.0
            spacing = player.width * 2
            cx, cy = player.centerx, player.centery
            offsets = [
                (0, 0),
                (0, -spacing),
                (0, spacing),
                (-spacing, -spacing // 2),
                (-spacing, spacing // 2),
                (spacing, -spacing // 2),
                (spacing, spacing // 2),
            ]
            for ox, oy in offsets:
                bx = max(24, min(WIDTH - 24, cx + ox))
                by = max(24, min(HEIGHT - 24, cy + oy))
                b["tnt_bombs"].append({"x": bx, "y": by, "timer": 0.0})
            play_boss_sound("wemmbu_obsc_summon")
            add_text("OBSC!", r.x - 10, r.y - 30, RED)
            return

        if assassin_invis_timer <= 0:
            if dist > melee_range * 0.85:
                r.x += round(dx / dist * b["speed"] * dt)
                r.y += round(dy / dist * b["speed"] * dt)
            elif b["normal_cd"] <= 0:
                b["state"] = "normal_combo"
                b["combo_step"] = 1
                b["timer"] = 0.0
                play_boss_sound("wemmbu_normal_hit")
                damage_player(10, attacker=b)

    elif b["state"] == "normal_combo":
        if b["combo_step"] == 1 and b["timer"] >= 0.32:
            b["combo_step"] = 2
            b["timer"] = 0.0
            if distance(player, r) <= melee_range + 16:
                play_boss_sound("wemmbu_normal_hit")
                if damage_player(10, force=True, attacker=b):
                    kb_x = (player.centerx - r.centerx) / dist
                    kb_y = (player.centery - r.centery) / dist
                    player.x += int(kb_x * 95)
                    player.y += int(kb_y * 95)
                    player.clamp_ip(screen.get_rect())
                    add_text("KNOCKBACK!", player.x - 18, player.y - 25, ORANGE)
            b["state"] = "chase"
            b["normal_cd"] = 1.25

    elif b["state"] in ("jump_reposition", "jump_up", "jump_hover"):
        # Traverse all three sides of the right triangle without teleporting.
        points = b.get("triangle_points", [b.get("reposition_target", r.center), r.center, r.center])
        idx = b.get("triangle_index", 0)
        target_pt = points[min(idx, len(points) - 1)]
        dxp, dyp = target_pt[0] - r.centerx, target_pt[1] - r.centery
        segment_dist = max(1.0, math.hypot(dxp, dyp))
        step = 420.0 * dt
        if segment_dist <= step:
            r.center = (int(target_pt[0]), int(target_pt[1]))
            idx += 1
            b["triangle_index"] = idx
            if idx >= len(points):
                b["jump_start"] = r.center
                b["jump_target"] = player.center
                b["state"] = "jump_slam"
                b["timer"] = 0.0
                b["jump_hit_done"] = False
                b["is_combo_slam"] = False
                play_boss_sound("wemmbu_skill1_fall")
            else:
                b["state"] = ("jump_reposition", "jump_up", "jump_hover")[idx]
                b["timer"] = 0.0
        else:
            r.x += round(dxp / segment_dist * step)
            r.y += round(dyp / segment_dist * step)

    elif b["state"] == "combo_prep":
        # Rise visibly from the previous impact point; no snapping/teleporting.
        target = (player.centerx, max(30, player.centery - player.height * 4))
        b["jump_target"] = player.center
        dxp, dyp = target[0] - r.centerx, target[1] - r.centery
        rise_dist = max(1.0, math.hypot(dxp, dyp))
        step = 420.0 * dt
        if rise_dist <= step:
            r.center = (int(target[0]), int(target[1]))
            b["state"] = "jump_slam"
            b["timer"] = 0.0
            b["jump_hit_done"] = False
            b["is_combo_slam"] = True
            play_boss_sound("wemmbu_skill1_fall")
        else:
            r.x += round(dxp / rise_dist * step)
            r.y += round(dyp / rise_dist * step)

    elif b["state"] == "jump_slam":
        # Step 4: Dive toward player at normal_speed * 1.5 (or * 2.0 on combo!)
        slam_speed = 420.0
        tx, ty = b["jump_target"]
        sdx = tx - r.centerx
        sdy = ty - r.centery
        sdist = math.hypot(sdx, sdy)
        step = slam_speed * dt
        if sdist > step:
            r.x += round(sdx / sdist * step)
            r.y += round(sdy / sdist * step)
        else:
            # Final movement is limited to the remaining distance; never snap/warp.
            if sdist > 0.0:
                r.x += round(sdx)
                r.y += round(sdy)
            if not b["jump_hit_done"]:
                b["jump_hit_done"] = True
                slam_hit_player = False
                if distance(player, r) <= player.width * 1.4:
                    if damage_player(40, force=True, attacker=b):
                        slam_hit_player = True
                        play_boss_sound("wemmbu_skill1_damage")
                        player_slow_timer = max(player_slow_timer, 3.0)
                        add_text("SLOWED! (DASH OK)", player.x - 18, player.y - 26, (130, 210, 255))
                else:
                    slam_hit_player = False
            else:
                slam_hit_player = False
            combo_chance = 0.40 if b["phase"] == 2 else 0.30
            if slam_hit_player and random.random() < combo_chance and b["combo_count"] < 4:
                b["combo_count"] += 1
                b["state"] = "combo_prep"
                b["timer"] = 0.0
                b["jump_target"] = player.center
                add_text(f"MACE COMBO x{b['combo_count'] + 1}!", r.x - 30, r.y - 32, (215, 130, 255))
            else:
                b["state"] = "chase"
                b["timer"] = 0.0
                b["is_combo_slam"] = False

    if b["state"] not in ("jump_up", "jump_hover", "jump_slam", "combo_prep"):
        r.clamp_ip(screen.get_rect())


def _choose_opposite_or_far_pos(origin_rect):
    """Warp to opposite side of the arena, or a far valid position if blocked by walls/player."""
    opp_x = WIDTH - origin_rect.centerx
    opp_y = HEIGHT - origin_rect.centery
    wall_margin = 70
    if (
        wall_margin <= opp_x <= WIDTH - wall_margin
        and wall_margin <= opp_y <= HEIGHT - wall_margin
        and math.hypot(opp_x - player.centerx, opp_y - player.centery) >= 145
    ):
        return (int(opp_x), int(opp_y))

    candidates = [
        (max(wall_margin, min(WIDTH - wall_margin, opp_x)), max(wall_margin, min(HEIGHT - wall_margin, opp_y))),
        (110, 110),
        (WIDTH - 110, 110),
        (110, HEIGHT - 110),
        (WIDTH - 110, HEIGHT - 110),
        (WIDTH // 2, 110),
        (WIDTH // 2, HEIGHT - 110),
    ]
    best = candidates[0]
    best_score = -1.0
    for cx, cy in candidates:
        cx = max(wall_margin, min(WIDTH - wall_margin, cx))
        cy = max(wall_margin, min(HEIGHT - wall_margin, cy))
        d_player = math.hypot(cx - player.centerx, cy - player.centery)
        d_self = math.hypot(cx - origin_rect.centerx, cy - origin_rect.centery)
        score = d_player * 1.2 + d_self * 0.6
        if score > best_score:
            best_score = score
            best = (int(cx), int(cy))
    return best


def _update_lord_doldemort(dt):
    global spell_clash
    b = boss
    r = b["rect"]
    b["timer"] += dt
    b["anim"] += dt
    b["avada_cd"] = max(0.0, b["avada_cd"] - dt)
    b["nprma_cd"] = max(0.0, b["nprma_cd"] - dt)

    if b.get("stun_timer", 0.0) > 0:
        b["stun_timer"] = max(0.0, b["stun_timer"] - dt)
        if b["stun_timer"] <= 0 and b["state"] == "stunned":
            b["state"] = "chase"
        return

    dx = player.centerx - r.centerx
    dy = player.centery - r.centery
    dist = max(1.0, math.hypot(dx, dy))
    if b["state"] not in ("avada_beam", "spell_clash"):
        b["facing"] = math.atan2(dy, dx)

    for bolt in b["nprma_bolts"][:]:
        bolt["life"] -= dt
        bolt["x"] += bolt["vx"] * bolt["speed"] * dt
        bolt["y"] += bolt["vy"] * bolt["speed"] * dt
        if not (0 <= bolt["x"] <= WIDTH and 0 <= bolt["y"] <= HEIGHT) or bolt["life"] <= 0:
            b["nprma_bolts"].remove(bolt)
            continue
        if math.hypot(player.centerx - bolt["x"], player.centery - bolt["y"]) <= 22:
            damage_player(10, force=True, attacker=b)
            b["nprma_bolts"].remove(bolt)

    if b["state"] == "spell_clash":
        if spell_clash is not None:
            spell_clash["time"] += dt
            if spell_clash["player"] >= 100.0:
                b["state"] = "stunned"
                b["timer"] = 0.0
                b["stun_timer"] = 4.0
                b["hp"] -= 75.0
                b["avada_cd"] = 27.0
                add_text("SPELL CLASH WON! -75 & STUN!", r.x - 50, r.y - 34, DOLDEMORT_BEAM_MAIN)
                spell_clash = None
            elif spell_clash["time"] >= 5.0:
                damage_player(30, force=True, attacker=b)
                b["state"] = "chase"
                b["timer"] = 0.0
                b["avada_cd"] = 27.0
                add_text("SPELL CLASH LOST! -30 HP", player.x - 35, player.y - 28, RED)
                spell_clash = None
        return

    if b["state"] == "avada_charge":
        b["avada_angle"] = math.atan2(player.centery - r.centery, player.centerx - r.centerx)
        if b["timer"] >= 1.3:
            b["state"] = "avada_beam"
            b["timer"] = 0.0
            b["avada_hit_done"] = False
        return

    if b["state"] == "avada_beam":
        # Fixed straight infinite line — cannot turn to follow player; boss is invulnerable
        if not b["avada_hit_done"]:
            end_x = r.centerx + math.cos(b["avada_angle"]) * 2000.0
            end_y = r.centery + math.sin(b["avada_angle"]) * 2000.0
            beam_dist = point_segment_distance(
                player.centerx, player.centery, r.centerx, r.centery, end_x, end_y
            )
            if beam_dist <= 22.0:
                damage_player(60, force=True, attacker=b)
                b["avada_hit_done"] = True
        if b["timer"] >= 0.65:
            b["state"] = "chase"
            b["timer"] = 0.0
            b["avada_cd"] = 27.0
        return

    if b["state"] == "nprma_warn":
        b["teleport_warn_timer"] -= dt
        if b["teleport_warn_timer"] <= 0:
            if b["teleport_target"] is not None:
                r.center = b["teleport_target"]
                r.clamp_ip(screen.get_rect())
            b["teleport_target"] = None
            b["teleport_origin"] = None
            b["state"] = "nprma_cast"
            b["timer"] = 0.0
            b["nprma_chain_count"] = 0
            b["nprma_flick_dir"] = 1
        return

    if b["state"] == "teleport_warn":
        b["teleport_warn_timer"] -= dt
        if b["teleport_warn_timer"] <= 0:
            if b["teleport_target"] is not None:
                r.center = b["teleport_target"]
                r.clamp_ip(screen.get_rect())
            b["teleport_target"] = None
            b["teleport_origin"] = None
            b["state"] = "chase"
            b["timer"] = 0.0
        return

    if b["state"] == "nprma_cast":
        # Flick wand back and forth releasing raw magic; 40% recursive chance to cast again!
        flick_sweep = math.sin(b["timer"] / 0.26 * math.pi) * 0.65 * b["nprma_flick_dir"]
        b["facing"] = math.atan2(dy, dx) + flick_sweep
        if b["timer"] >= 0.26:
            base_ang = math.atan2(player.centery - r.centery, player.centerx - r.centerx)
            spread = 0.14 * b["nprma_flick_dir"]
            ang = base_ang + spread
            b["nprma_bolts"].append({
                "x": float(r.centerx + math.cos(ang) * 28),
                "y": float(r.centery + math.sin(ang) * 28),
                "vx": math.cos(ang),
                "vy": math.sin(ang),
                "speed": 490.0,
                "life": 3.0,
                "flick_dir": b["nprma_flick_dir"],
            })
            b["timer"] = 0.0
            b["nprma_flick_dir"] *= -1
            b["nprma_chain_count"] += 1
            if random.random() < 0.40 and b["nprma_chain_count"] < 15:
                add_text(f"NPRMA CHAIN x{b['nprma_chain_count'] + 1}!", r.x - 32, r.y - 34, DOLDEMORT_BEAM_MAIN)
            else:
                b["state"] = "chase"
                b["nprma_cd"] = 17.0
        return

    if assassin_invis_timer <= 0:
        if b["avada_cd"] <= 0:
            b["state"] = "avada_charge"
            b["timer"] = 0.0
            play_boss_sound("doldemort_skill1")
            add_text("AVADA KEDAVRA!", r.x - 30, r.y - 34, DOLDEMORT_BEAM_MAIN)
            return
        if b["nprma_cd"] <= 0:
            b["teleport_origin"] = r.center
            b["teleport_target"] = _choose_opposite_or_far_pos(r)
            b["teleport_warn_timer"] = 0.50
            b["state"] = "nprma_warn"
            b["timer"] = 0.0
            play_boss_random_sound("doldemort_skill2_pool")
            add_text("NPRMA WARP!", r.x - 24, r.y - 34, DOLDEMORT_BEAM_MAIN)
            return
        if dist < 130 and b["timer"] > 2.2:
            b["teleport_origin"] = r.center
            b["teleport_target"] = _choose_opposite_or_far_pos(r)
            b["teleport_warn_timer"] = 0.50
            b["state"] = "teleport_warn"
            b["timer"] = 0.0
            add_text("BLINK WARNING!", r.x - 25, r.y - 30, (165, 245, 175))
            return
        if dist > 230:
            r.x += round(dx / dist * b["speed"] * dt)
            r.y += round(dy / dist * b["speed"] * dt)
        elif dist < 155:
            r.x -= round(dx / dist * b["speed"] * 0.75 * dt)
            r.y -= round(dy / dist * b["speed"] * 0.75 * dt)
    r.clamp_ip(screen.get_rect())


def update_special_boss(dt):
    if boss is None:
        return
    if boss["name"] == "WEMMBU":
        _update_wemmbu(dt)
    elif boss["name"] == "LORD DOLDEMORT":
        _update_lord_doldemort(dt)


def _draw_wemmbu_crown(cx, top_y):
    """Draw a royal golden crown on top of Wemmbu's Phase 2 purple form."""
    crown_pts = [
        (cx - 16, top_y),
        (cx - 18, top_y - 14),
        (cx - 8, top_y - 6),
        (cx, top_y - 18),
        (cx + 8, top_y - 6),
        (cx + 18, top_y - 14),
        (cx + 16, top_y),
    ]
    pygame.draw.polygon(screen, (255, 215, 55), crown_pts)
    pygame.draw.polygon(screen, (255, 245, 170), crown_pts, 2)
    pygame.draw.circle(screen, (185, 95, 255), (cx, top_y - 6), 3)


def _draw_wemmbu(b):
    r = b["rect"]
    cx, cy = r.center

    # Gold-Green explosion of light on death/rebirth into Phase 2
    if b["phase_flash"] > 0:
        progress = 1.0 - (b["phase_flash"] / 1.25)
        outer_r = int(28 + progress * 155)
        mid_r = int(18 + progress * 110)
        inner_r = max(6, int(55 * (1.0 - progress * 0.7)))
        pygame.draw.circle(screen, (255, 215, 65), (cx, cy), outer_r, 5)
        pygame.draw.circle(screen, (65, 245, 130), (cx, cy), mid_r, 4)
        pygame.draw.circle(screen, (245, 255, 190), (cx, cy), inner_r)
        for ray_i in range(12):
            ang = ray_i * (math.tau / 12.0) + progress * 2.2
            ray_col = (255, 215, 65) if ray_i % 2 == 0 else (65, 245, 130)
            rx = cx + int(math.cos(ang) * (outer_r + 14))
            ry = cy + int(math.sin(ang) * (outer_r + 14))
            pygame.draw.line(screen, ray_col, (cx, cy), (rx, ry), 3)

    for orb in b["white_orbs"]:
        pygame.draw.circle(screen, WHITE, (int(orb["x"]), int(orb["y"])), 8)
        pygame.draw.circle(screen, (200, 230, 255), (int(orb["x"]), int(orb["y"])), 11, 1)

    for burst in b["white_bursts"]:
        t = burst["timer"]
        expand_ratio = min(1.0, t / 1.0)
        fade_ratio = 1.0 if t <= 1.0 else max(0.0, 1.0 - (t - 1.0) / 0.30)
        outer_r = max(4, int((player.width * 0.55) * expand_ratio))
        inner_r = max(2, int(outer_r * 0.62))
        surf = pygame.Surface((outer_r * 2 + 8, outer_r * 2 + 8), pygame.SRCALPHA)
        center_s = (outer_r + 4, outer_r + 4)
        pygame.draw.circle(surf, (255, 255, 255, int(115 * fade_ratio)), center_s, outer_r)
        pygame.draw.circle(surf, (235, 245, 255, int(175 * fade_ratio)), center_s, inner_r)
        screen.blit(surf, (int(burst["x"] - outer_r - 4), int(burst["y"] - outer_r - 4)))

    tnt_size = player.width
    for bomb in b["tnt_bombs"]:
        bx = int(bomb["x"] - tnt_size // 2)
        by = int(bomb["y"] - tnt_size // 2)
        flash_phase = int((bomb["timer"] / 2.25) * 6) % 2 == 1
        if flash_phase:
            pygame.draw.rect(screen, WHITE, (bx, by, tnt_size, tnt_size), border_radius=4)
        else:
            band_h = tnt_size // 3
            pygame.draw.rect(screen, RED, (bx, by, tnt_size, band_h))
            pygame.draw.rect(screen, WHITE, (bx, by + band_h, tnt_size, band_h))
            pygame.draw.rect(screen, RED, (bx, by + band_h * 2, tnt_size, tnt_size - band_h * 2))
            draw_text("TNT", bx + 5, by + band_h, BLACK, small_font)
        pygame.draw.rect(screen, BLACK, (bx, by, tnt_size, tnt_size), 2, border_radius=4)

    for exp in b["tnt_explosions"]:
        pygame.draw.circle(screen, ORANGE, (int(exp["x"]), int(exp["y"])), exp["radius"], 4)
        pygame.draw.circle(screen, YELLOW, (int(exp["x"]), int(exp["y"])), int(exp["radius"] * 0.6), 3)

    if b["state"] == "jump_reposition":
        pygame.draw.circle(screen, ORANGE, b["reposition_target"], 20, 2)

    if b["state"] in ("jump_up", "jump_hover"):
        tx, ty = b["jump_target"]
        pygame.draw.circle(screen, RED, (int(tx), int(ty)), int(player.width * 1.4), 2)
        draw_text("!", int(tx) - 3, int(ty) - 10, RED)

    # Combo animation: 4 stacked silhouettes aligned vertically above the player's head
    if b["state"] == "combo_prep" or (b["state"] == "jump_slam" and b["is_combo_slam"]):
        body_col = (150, 65, 225) if b["phase"] == 2 else b["color"]
        for stack_idx in range(1, 5):
            ghost_rect = pygame.Rect(0, 0, r.width, r.height)
            ghost_rect.center = (player.centerx, max(24, player.centery - player.height * stack_idx))
            pygame.draw.rect(screen, body_col, ghost_rect, 2, border_radius=8)

    # Phase 2: Purple body + Golden crown on top of head
    is_phase2_visual = b["phase"] == 2 and (b["state"] != "revive_burst" or b["timer"] >= 0.45)
    body_col = (150, 65, 225) if is_phase2_visual else b["color"]
    outline_col = (230, 175, 255) if is_phase2_visual else WHITE
    pygame.draw.rect(screen, body_col, r, border_radius=8)
    pygame.draw.rect(screen, outline_col, r, 2, border_radius=8)
    if is_phase2_visual:
        _draw_wemmbu_crown(cx, r.top - 2)

    mx = cx + int(math.cos(b["facing"]) * 34)
    my = cy + int(math.sin(b["facing"]) * 34)
    pygame.draw.line(screen, (150, 110, 70), (cx, cy), (mx, my), 4)
    pygame.draw.circle(screen, (200, 210, 225), (mx, my), 9)


def _draw_emerald_laser(start_pt, end_pt, anim_phase, width_scale=1.0):
    """Draw an emerald laser (#1EF268) with bright core (#E8FFF0) and lightweight lightning (#00A859)."""
    sx, sy = start_pt
    ex, ey = end_pt
    dx, dy = ex - sx, ey - sy
    length = max(1.0, math.hypot(dx, dy))
    nx, ny = -dy / length, dx / length

    outer_w = max(4, int(13 * width_scale))
    main_w = max(3, int(8 * width_scale))
    core_w = max(2, int(3 * width_scale))

    pygame.draw.line(screen, DOLDEMORT_BEAM_ARC, (int(sx), int(sy)), (int(ex), int(ey)), outer_w)
    pygame.draw.line(screen, DOLDEMORT_BEAM_MAIN, (int(sx), int(sy)), (int(ex), int(ey)), main_w)
    pygame.draw.line(screen, DOLDEMORT_BEAM_CORE, (int(sx), int(sy)), (int(ex), int(ey)), core_w)

    # Lightweight jagged lightning overlay (8 segments, low CPU cost)
    segments = 8
    pts = [(int(sx), int(sy))]
    for i in range(1, segments):
        t = i / segments
        jitter = math.sin(anim_phase * 28.0 + i * 2.3) * 11.0 * width_scale
        px = sx + dx * t + nx * jitter
        py = sy + dy * t + ny * jitter
        pts.append((int(px), int(py)))
    pts.append((int(ex), int(ey)))
    pygame.draw.lines(screen, DOLDEMORT_BEAM_ARC, False, pts, 2)


def _draw_lord_doldemort(b):
    r = b["rect"]
    cx, cy = r.center
    wand_tip = (
        int(cx + math.cos(b["facing"]) * 32),
        int(cy + math.sin(b["facing"]) * 32),
    )

    if b["state"] in ("teleport_warn", "nprma_warn") and b["teleport_target"] is not None:
        tx, ty = b["teleport_target"]
        pygame.draw.circle(screen, DOLDEMORT_BEAM_ARC, (tx, ty), 32, 3)
        pygame.draw.circle(screen, DOLDEMORT_BEAM_MAIN, (tx, ty), 22, 2)
        label = "NPRMA WARP!" if b["state"] == "nprma_warn" else "TELEPORT"
        draw_text(label, tx - 36, ty - 42, DOLDEMORT_BEAM_MAIN, small_font)

    for bolt in b["nprma_bolts"]:
        bx, by = int(bolt["x"]), int(bolt["y"])
        ang = math.atan2(bolt["vy"], bolt["vx"])
        perp = ang + math.pi * 0.5
        p1 = (bx + int(math.cos(perp) * 14), by + int(math.sin(perp) * 14))
        p2 = (bx - int(math.cos(perp) * 14), by - int(math.sin(perp) * 14))
        pygame.draw.line(screen, DOLDEMORT_BEAM_ARC, p1, p2, 6)
        pygame.draw.line(screen, DOLDEMORT_BEAM_MAIN, p1, p2, 3)
        pygame.draw.circle(screen, DOLDEMORT_BEAM_CORE, (bx, by), 4)

    pygame.draw.circle(screen, (40, 65, 50), (cx, cy), 27)
    pygame.draw.circle(screen, DOLDEMORT_BEAM_MAIN, (cx, cy), 27, 2)
    pygame.draw.line(screen, (165, 125, 80), (cx, cy), wand_tip, 4)

    if b["state"] == "avada_charge":
        # Blinking green star at wand tip during 1.3s charge
        if int(b["timer"] * 12) % 2 == 0:
            wx, wy = wand_tip
            star_pts = []
            for i in range(8):
                ang = i * (math.pi / 4.0)
                rad = 16 if i % 2 == 0 else 6
                star_pts.append((wx + int(math.cos(ang) * rad), wy + int(math.sin(ang) * rad)))
            pygame.draw.polygon(screen, DOLDEMORT_BEAM_MAIN, star_pts)
            pygame.draw.circle(screen, DOLDEMORT_BEAM_CORE, (wx, wy), 5)
        if selected_class == "Wizard":
            draw_text("RIGHT ARROW: SPELL CLASH!", cx - 95, cy - 52, DOLDEMORT_BEAM_MAIN, small_font)

    elif b["state"] == "avada_beam":
        end = (
            wand_tip[0] + math.cos(b["avada_angle"]) * 2000.0,
            wand_tip[1] + math.sin(b["avada_angle"]) * 2000.0,
        )
        _draw_emerald_laser(wand_tip, end, b["anim"], width_scale=1.15)

    elif b["state"] == "spell_clash" and spell_clash is not None:
        ratio = max(0.05, min(0.95, 0.25 + 0.55 * (spell_clash["player"] / 100.0)))
        clash_x = player.centerx + (wand_tip[0] - player.centerx) * ratio
        clash_y = player.centery + (wand_tip[1] - player.centery) * ratio
        clash_pt = (int(clash_x), int(clash_y))

        # Emerald green beam from Doldemort to clash orb
        _draw_emerald_laser(wand_tip, clash_pt, b["anim"], width_scale=1.0)

        # Orange beam from Wizard player to clash orb
        pygame.draw.line(screen, (255, 120, 20), player.center, clash_pt, 10)
        pygame.draw.line(screen, (255, 185, 65), player.center, clash_pt, 6)
        pygame.draw.line(screen, (255, 245, 205), player.center, clash_pt, 2)

        # Distorted/wobbly glowing clash orb between the two beams
        wobble_pts = []
        for i in range(12):
            ang = i * (math.tau / 12.0) + b["anim"] * 9.0
            wobble = 14.0 + math.sin(b["anim"] * 24.0 + i * 1.9) * 5.5
            wobble_pts.append((
                clash_pt[0] + int(math.cos(ang) * wobble),
                clash_pt[1] + int(math.sin(ang) * wobble * 0.82),
            ))
        pygame.draw.polygon(screen, DOLDEMORT_BEAM_MAIN, wobble_pts)
        pygame.draw.ellipse(
            screen,
            (255, 185, 65),
            (clash_pt[0] - 13, clash_pt[1] - 10, 26, 20),
        )
        pygame.draw.circle(screen, DOLDEMORT_BEAM_CORE, clash_pt, 7)


def draw_special_boss():
    b = boss
    if b is None:
        return
    n = b["name"]
    if n == "WEMMBU":
        _draw_wemmbu(b)
    elif n == "LORD DOLDEMORT":
        _draw_lord_doldemort(b)

    bw = 420
    bx = (WIDTH - bw) // 2
    by = 20
    pygame.draw.rect(screen, RED, (bx, by, bw, 18))
    pygame.draw.rect(screen, GREEN, (bx, by, int(bw * max(0.0, b["hp"]) / b["max_hp"]), 18))
    pygame.draw.rect(screen, WHITE, (bx, by, bw, 18), 2)
    phase_suffix = " (PHASE II)" if n == "WEMMBU" and b.get("phase") == 2 else ""
    draw_text(f'{n}{phase_suffix}  {max(0, int(b["hp"]))}/{int(b["max_hp"])}', bx + 5, 43, WHITE)
    if _is_boss_invulnerable():
        draw_text("INVULNERABLE", bx + 5, 63, YELLOW, small_font)

    if spell_clash is not None:
        draw_text("SPELL CLASH - TAP SPACE RAPIDLY (5s)", WIDTH // 2 - 165, HEIGHT - 102, ORANGE)
        pygame.draw.rect(screen, RED, (WIDTH // 2 - 150, HEIGHT - 72, 300, 18))
        pygame.draw.rect(screen, ORANGE, (WIDTH // 2 - 150, HEIGHT - 72, int(300 * min(1.0, spell_clash["player"] / 100.0)), 18))
        pygame.draw.rect(screen, WHITE, (WIDTH // 2 - 150, HEIGHT - 72, 300, 18), 2)
        draw_text(f'{int(spell_clash["player"])}%', WIDTH // 2 - 16, HEIGHT - 71, WHITE, small_font)


# ================= END ADDITIONAL BOSSES =================ame.init()

# ============================================================
# EMBEDDED AUDIO: DINO JUMP SOUND (WAV encoded as Base64)
# ============================================================
DINO_JUMP_SOUND_B64 = """
    UklGRkZaAABXQVZFZm10IBAAAAABAAEARKwAAIhYAQACABAATElTVBoAAABJTkZPSVNGVA0AAABMYXZmNjMuMS4xMDEAAGRhdGEA
    WgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
    AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
    AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
    AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
    AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
    AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAQAAAAAAAAAAAAAAAAAAAAAAAAAA
    AAAAAQAAAAEAAAABAAEAAAABAAAAAQAAAAAAAAAAAAEAAAABAAEAAAAAAAAAAQABAAEAAQABAAEAAQACAAEAAgAAAAAA//8AAAIA
    AQAAAAAAAQABAAIAAwABAAAA//8BAAIAAAD/////AAACAAMAAQABAAAAAQAAAAAAAAD+//////8CAAIAAQAAAAEAAgAAAAEA//8B
    AAEAAgACAAMACAAFAAQA//8AAAMAAQABAP3/AQD//wEA///7//3///8BAP//AgD//////P/+/wMAAAADAP////8DAAIAAwAAAP3/
    +//4//f//v8AAAQAAgD//wEA//8DAAQAAwD8//7/AgAAAAAA+//+/wMAAwD+//3/AgAEAAEA/P/9//7/AgABAPv//v8EAAUABwAB
    APv////7//7/AAADAAoAAQD6//v/AAADAPn/9////wMABQD7//n/AwAEAP3/+f8EAAYACQAEAAEABQAAAP7/+P8AAP3/+P/5//b/
    AgD4//P/8f/u//r//P///wMAAgAEAAAA/f////b/+//8//r/AgD//wMABAD///z/AgAEAAAAAAAFABAACwAJAAIAAgALAAQAAAD+
    /wIABwANABMAEAAGAAYACwAMAAQA/P8GAAYABwADAPz/AQABAP3////+//7//P/5/wcA/f/3//3/+v8LAAUA+v/1//T/+v8AAAgA
    CgANAP3/+f/+//r//P/8/woADAABAAEA//8BAAcAAAD9//7//v8EAAUABAD9/wMABQADAPn/6P/9/wsABwACAP//AwACAP//9/8F
    AAYAAQAFAPb/+v/z//T//f/5/wcA///3//z//v/+//r//v8IABYA///t//f/+/8DAP3/+////wMAAgD///3/+P///wUA///9//j/
    +/8OAAwABAAAAP7/AADv//j/BAAJABAACwAFAPf/8//x/wkACwAAAAAA7v///wMA9v/4//j/+v/4//P/+P/z/+v/9f/2////+P/p
    //H//P/9//P/9f8DAA8AEAAOAAcAAAD8/wUADgD9//3/AAAOABoAEQALAAwAFQAPAAUABAARAA4AEgATAAYAEQADAAAABQD7/wUA
    CgAOABUAEgAcABQA/f/9/+v///8DAPT/+v/r//z/8//t/+//8f/3/+n/+/8EABEACgD0//z/CgALAO//+P8IAAoACADw//f/CQAB
    APX/6f/8/wwAAgAKAP3//P/3/+n//f8GAA4AEAD8//f/BwAKAAMA9f/u//3/BwAEAPT/+P8IAAsA+f/1//7//P8DAPT/8f8AAAcA
    AQABAAIA+f8KABMAFgAKAO//5f/k/+T/8f/9/wEABQDt//v//v8FABMA8v/z//H//f8DAP7/BQAFAPb/4P/y//L//P/v/+P/7f/y
    /wMA5//i/+b//P8SAAcACgABAAIA/P////f/9//+//f//P/1/woACwD7//D/7P/0//D/+f/z//D/8v/6/woABwD2/+f/2v/Z//b/
    8//w/+z/9f8KAAAABgD+//T/7v/9/wEA7f/u/+r/7f/o//n/9f/0/wQAAAAMAP7/DQASAAkADAD//woABgAAAP7/BgAGAPL/7P/u
    /wMAAwD5/+//7P/4//b/+f8EAAkACAD5/wEAFgAGAAIAAwD5/woADAADAP//+f/7/wEABgD+//n/+//x/+3/+P8DAAYABAD9/wEA
    AwD7//n//P/5/+b/4f/v/+//8v/t/+f/7f/y//n/AgD+////+v/s//7///8DAO3/3f8GAAUADgAJAAMABwABAAoA///9//j/+f/s
    //n//f/o//z/7P/9//v/8/8DAAEAEwADAAMABwAHAP//AQAJAAIAAwD9/wcABAD3//7/DAANABcAFwAPABcABwARABMAGQAZABYA
    IgAOAAwA+v/z//j/8P/5//H/+/8CAAwAFwATABMAAgD+//L/9P8CAAIAAwAAAA0ACQAAAPT/7//z/wQAEwAAAAQA///3//D//f8L
    ABEAEwABAA0ACgAZABIA///7//P/BQD1//P/9v/+/w8ACAD2//n////2/wcAAAAFAAoA///4//b/9v/9/wkA/v8HAAUABwDq/+n/
    BwD+/wQA7P/0/////v/+//z/CwD///3/9P/4/+r/7//6//3/CwDo/+r/9//4/+//6f/u//r/BgD+/wMA///+/wAAAgD6/+n//f8L
    APr/+//q/+//IAAFAOL/4v8FAAsABAASABQAGgACAPv/8f/3/w8AEQD8/wYABQDs//n/9P/6//H/8f/0//v/BAAFAPT/6/8CAPb/
    CAACAO3/4v8PABsACQAOAAMACQASABsA/v/s//f/FAD+/yEASABWChgchSI/Ik8h/x92H08ezh24HD0cQBudGgAaKRmPGKsXPRde
    FgoWVRXFFBQUvhMqE7ISLBKFEWkRmxCWEHAPsQ++DuEOl/5K2dbIkMijyTPMBM0Dz8XPZdFO0tzTG9UN1lPXa9jP2Xvay9tx3J7d
    W95p3/DfA+Hl4XniqePL4ynlR+W/5qbmNejd51X0NRoeLnsv3i40LJQrxClJKcUn7SalJaok/iO8IvYh6iBFIPYecR5THcwc/xt4
    G4YazRk8GTQYKxjpFvsWmhXdFWgU7RR9CLHi9c6ozWLOBNGL0WHTEtSS1XTWwde/2KrZ8dq02/PcmN3Z3pjfxOBF4SHi5+Kl40nk
    9OQh5onmgefA59Lotugc6s/pT/oKIKkwOTEoML8tDy1BK4kqHiksKPEmHybtJNQjFiMaIlIhTiCDH1ce9h3eHFMciRvHGvcZQxmO
    GM0XVRfOFj0WzxUJFU374Nh5zlLOPtDb0U/TYdSS1d/W9dcP2cbZJtvx2wXdv93k3offnuBA4Uri9+Kr43zk5OQi5ifmqOd75yrp
    tOgP6rTp6u+sE2UtjjENMX0urS3zKzwruynaKJcnpCaMJWYkjCOqIuAhhiDfH/IeUx4fHakcsRsWG24auhkJGTcY3RfwFsMWlBV6
    FVEAJtyozsHOGtAS0gjTZdSE1brW99f/2PvZ+trq29Lcy93p3sDfjuAv4UHi7eLr41LkIOXv5VvmxeeX5yvpvuh96uXpJvM1GE0v
    ZDHUMBkugi2dK7sqoCluKHMnOyZbJVQktCNVIpchlCDJHw0fGB6OHYIc1hsSG14a0xnHGIgYbBdOFyoWKxbFE2v2R9ZUzovO8tBC
    0o/T39Th1RPX99dj2QHaRdvk2+bcBN713uHfqeDP4WDiU+P745TkceUK5vjmiOdL6Lfom+nc6frqPATpJo4xLzFYL6Atdiz2KjYq
    6ygkKNMmESbjJOwj/iLrISkhMCBHH04ekR2wHCIcUhukGgEaHhliGLsXQxeaFgMWiRWpAHfctc7mziLQa9Ij09fUWNXY1sTX79gA
    2vDaBdzU3Afekt7H34rgmeFG4jLj2uN65HzlvOXk5lrnQOhm6Irpuem96jYEkiZfMeEwQy9xLWAsECt6KtYoHijWJskl0SS/I+Qi
    syEkIfwfgh9OHqsd1BwHHHUbWhoLGv0YzRh0F5MXPBZdFgUUlfaY1nzO3M4H0ZvSp9Pr1MXVKtcA2ETZONpV2x/cNN1D3uPeGeB8
    4KbhReI5497jmOSD5drl9+Yi59voSugo6oHp9e8rE4stSzHhMDwuUS3WK9wqtilcKKUnZiZ3JVIkpiNzIoMhwSDeHwQfEx5xHXEc
    8xsXG3oavRndGDYYIhdJF/MVPxaYBTLgSM8kz+fPbtL40uTUgdWz1rbX0tgu2hPbG9yU3Bjeq97V30vgM+EU4t3iqOMj5DPlp+X8
    5tjmbugU6MXpXOkp7WQOZytCMdAwai5ZLcYrCivsKZ0oiSc+JmklQyR3I2wioSG9IO0fOx88HngdmhzTGyobpxq2GdsYMBjLFzYX
    UBYnFiYBu9z9zhbPLdCZ0nPT/dR+1R/XHdhG2S/aINtk3O/cJd7I3vXfXeCQ4VziYOPv42jkduXA5SLn7uaB6Bjo6Okw6WzyvRei
    LgYxeTDkLTUtTiuiKhkpcyhrJxsmSCXwI2YjNiJZIV4g6x+DHhQeGh1lHAcckxqKGjYZMRm+F+gXpRb1FrcSx/G+1K/OJs+V0W/S
    RtQu1VPWg9d72NzZq9qn23nc1N2b3rPfP+AX4ZbhmeKo4xbkK+VE5azmwuYH6BDoZ+lY6Svt/Q1gKyox7zBWLmgtgCu5KokpMyiR
    JywmZSUrJG0jLyJ2IZkg3h/PHiIeNh1MHMQbtRqbGiwZShkDGNIXdxbRFqwS4/HY1NbONs+w0e7SU9Qf1W3WbdfT2K7ZodrR23nc
    yt0s3oDfEuBF4dfh1+LL4w/kJuVh5bLmnOYX6Lznien/6F7v+BLlLOYwpzDRLSAtlSuuKkopLygAJzsmgCUUJEoj4CFSIU0g2h97
    Hr0d/hxOHMcbxRpyGvsYBxnIFyoYfhYGF1cKHOQ/0DfPGtCI0jjT8tR91QfX5Nft2ObZK9sJ3Andlt7b3gHgoODQ4SDi9eLt467k
    cOUb5tHmLudw6G7ofumx6ZL+RyPzMNIwIC8dLSEsxyrmKaYo5iejJq4lnCSlI28inCG9IAogQx9oHrQdxxwsHMoawhqzGUUZAhju
    F8QW/RYhE+/xz9TqzmHPL9Lb0pTUadUA14jXlti42cjaHNyH3PHdft743/DfJOHy4dvixuOM5HjlueXP5svmVuhq6Gzpn+mf/kcj
    bDDbMAIvAC0OLMEqnClrKLQnviaGJR8kpCN1IsMhcyANIPceUh5JHVcc5xutGrUaWBlmGbQXZxgQFskW2w1x6NLRD8/Rz2bSNdOy
    1MvVM9cD2P3YFNpC2wfcPd0I3ufejN+b4LLhYuJD46/j8uRJ5UfmZeby56PnLOns6LzssQ3FKu0wjjAjLtosYSuAKgIpByhOJxgm
    QyUiJCcjMyISIY8gwR+0HnUdwBxsHFwb1BqqGX0ZKhhWGAwX9xb6FFr3qNdAz33PptHu0m7UndWI1tnXtdi82cvaz9vS3LXdnN5Z
    3yXgJOE44jrjoeN55C/lB+au5p7nzeeq6CzpEOpkAwEmrzBgMMIuKC0TLF8qoClRKKonYyZZJVYkISNvIlUhyCDfH+8e3h00HVEc
    iBsLG+wZmhmEGGkYLxfzFggWnvw22kDPhs9G0RXT8dO01VvW4ddw2NvZ89p728Lca92a3lPfkuD04ELi6OKS46nk0+Qj5jHml+eS
    5yXpuegx644IYyjDMGcwjC7XLOQrPypUKewnPycqJh8lSSQoI4IiNCGHIEUf2B6ZHeccXBw9G+IavBkDGiAYehiZFlAX3hB47W/T
    rs/Rz1PSd9O61MXV9dZZ2AXZCtoR2zfcKN0V3gLfmt/J4KHhkOI34xjk1+RD5ULmYObF58/njemv6Fr1MBs5L0wwyS8QLVgssSoP
    Kp4ooyebJp0l6iQzI88i2SH+IO4fIB8gHj4dthyyGzUbQRrqGfMYihh6F0QXIhbR/FTaXs/nz2/RT9NE1JvViNYQ2MTY69m92q/b
    1Nxa3a/ehd+f4DfhV+Lb4oPjmeT55P7lTua+54bnDelc6B31JxsXL/ovhS++LHsskyrEKX0ohydiJkslxCRfIxojgyEKIc0f7h4k
    HhodeRyTG20bIxoGGp0Y7xgOF3gXixO68mzVjM//zzfSZtPt1NXV/9YH2OPYZdog2zDc3dwI3r/ent+s4H7hhOIY4xDkh+Sf5eXl
    uOZU5yPomuig6QwDfCVYMAIwbS6/LIUrHypLKRYoOCfVJQ4lISQ3I04iEyFlIEcf0h7NHewcKRyJG8UavhmPGXEYVxgFF0cXnwYQ
    4UHQEdDL0EvT5dOx1T3Wutet2KHZ6dqW26HcQ9293kPfX+Ap4UHi0eJ943nk9+QJ5j7mhed/59Lohugc+d0egy+mLwUvmCwFLFoq
    gSktKCUnFyYrJVIkECN0IiEhkSCQH64ewB03HXccjxvjGsEZtRmEGEsYIxdoF84GOuF10C7Q1tAt09DTk9U41sfXydjN2d3aoNvj
    3LzduN5X34rgOeE54rLikuNW5BDlw+VP5m3nu+fB6N7o7f1JIhAw5i+JLsIs+StMKmEp+ifzJu4l+iQKJP4iCyIAIUEgQh+DHqYd
    Rh1MHIQb1hoIGk4ZtRjfF1UXUhYR/Wfa58//z9jRadNj1MTVndb41yLZOtrT2mTcGN0V3vHeBeDT4J3hVOLF4hfkT+Si5Z3l7+bM
    5nboKuh07v8REywJMMwv6Sw6LJwqFiqEKH4ncyZdJZok4yKEImEhxyB4H+EeER5xHZ8crBtCGzQaJhrBGKsYOhd9F5AGE+Gu0AbQ
    DNGR0ynUwdV/1sHXmdgJ2jvbFdwY3cHd1N6i34rgbeFb4tfineMo5FzlneWg5vbm+ede6IjqCQgdKCUwAzC3LZ8sBSsfKtoo5Cf2
    JlElhyRTI90ilSEBIc8fZB84HnEdyRzGG6kbMhqEGswY7hhTF7oXCQtc5XfREtD30FLT8dOw1YvWmNeU2PPZ9NrY2+rc4N3N3r3f
    cOBQ4SDi1uL640rkZOVe5bfmv+ZP6BTo7+vcDDgqKTDNLxktWSzmKtUphCigJ6UmZyWgJEwjyyJVId4g2R/2Hj8eXB2kHKkbGRtH
    GssZOBlIGL4XmxZy/aDaLNA60CDSgdPc1CTWHtdp2OzYVNoI23Pc/9xi3ujeC+DP4HjhbeIT44PkW+Sy5dblKuc556XoWOjX+N4e
    Bi8BMKouoiynK+cpWykxKEQnqyU9JcgjQCPgIU4hRCBcH7cewB1lHcwb2Bs1Gmga4hgSGYIXzxd9Cz7lc9HozyPRS9NE1LzViNYV
    2JXYNNr82hDc4dz43YTeyt9z4C7hNOK24t7jPeSt5VflSOfQ5nXoAui29LgabS4kMOcurSyzKzAqUCn8J0En8yUOJQIkDiPtIYAh
    LyCLH5kewx0OHSQc6RtjGnca7BhBGVgXBRg3C2Hlc9H2z9rQYdNm1NnVkNbt1xnZ/tny2uTb8tzB3cneq99b4EXhMuIy45DjpuQW
    5eTl0eYh51/oK+hm/dAhyC+5L3Qu/CsgK7Yp/CjEJ3cmpyVwJM8jlCIiItQgDCBLHxsevB2yHCkcxxrpGmcZPhkgGPgX4RVI+DrY
    FdDP0F/S0NNR1YHWPNdk2IbZl9rC24vcf90J3m3fDuAD4d/hceKP49XjHOVc5fnmkuaB6M/n9PAvFiIteS//LjEszisPKkUpMigJ
    JyUm2yQNJAsjTyIqIUogah+XHtEd/RxpHHIb6BrxGSAZtRjOF34XZQJA3nDQp9D30fDTvdRs1t3WV9hV2VPaSdsm3HHdzN0c39/f
    B+F54VXiaOPf4zblGuWx5l3mFOig5xjuORGYK4wvNi9oLOIrSyqGKT0oByd6JhUlTiT0ImciNiGPIGcftR4BHsocaRxYGzgb0RmL
    GXoYLhj4Fnb9Xttl0NXQWdIl1NLUWtYN15XYg9lu2qjbg9yp3TneY9/83xzhs+G14objLeRL5WHl2eZp5k3o5ues9CIaSi5wL6Uu
    CSygK+UpVSnlJ+kmDiagJOQjoyJUItIgXSAiH5Ye4R2VHEAczBrKGlUZyBm4F0IY5hG47kDUiNDt0HbTM9S11b/W29cE2dTZL9vH
    2yPdzd3Q3oPflOBK4RviQuN749XkJeWr5mPmD+ii57jrjwzNKXUvJC/rLMQrgCpyKUsoPicoJvQkMiT8IkgiGSF2IKgf3B7mHesc
    aRxHG/oarRl8GS8YkxjtFYj4TNgz0MnQw9JE1F/VV9Z918fYgdkE26nbxdyW3cveiN8U4C3hx+Hx4njjgeTf5B3mS+af513nyuma
    B3snhi9GL0ct2SuIKnUpVigqJ2Em8SQWJBIjTSJNIY4gnx/LHigeIh13HFUbLhv1GdMZdhhsGC4Wmfhw2JHQytDn0gvUUdWL1pjX
    /9iV2evat9sC3Zndvd6A31ngX+Hx4efiPuOf5LLkHuYM5sXnMuei7R4RXystL/UuRCyyK/opHSngJ9Um1yWgJPIjkiJBItYgPiAd
    H2YexB34HEgcHxv8GocZwBnZF6gYwgsG5uzRzNBe0enTqdRl1vzWVthb2WjajNtN3Jjd8t0w38vfHuGQ4Y3iNuPl4wblIuVx5qjm
    2ucV6DX9kCEULz8vzC3iK8gqpil6KCsneiY7JYMkTSOZInEhoyDbH9YeBB4hHb4cpRt1G+sZDxpiGMAYoRS981XWrdC80EvTVdTR
    1e/W/Ncy2e3ZQdvg2z/du93q3pLfjeA64SfiMON/47Tk1eR35lzmvueC5yv46B23LlIvGy4KLAUraimHKBQncSZaJackXSOEIogh
    wCDjHwAfah5FHd4chBuRGwoaAhpPGMcYvhTL83rWodAV0TzTQNTi1SLXGNj42B7aOtvG2wPdtN3o3pPfr+Bl4QTiMuOx42bkEuU+
    5nTmaufP5738hCG7LgkvhC2VK+IqIimmKPcmZSYzJWokSyN0InYhlSCyH7ceQh4OHdQcextcG80ZEBpzGIQYDgwq5l/S9tD10UbU
    ydRz1h/XvtiN2araHdux3H/dSN5L3+zfGeGl4cPi9eKU5IDkCuar5ZPnVedy7RYR6yoqL3IuMSyQK84pFSmLJ/gmpiXHJLcjvCIj
    IuMgJCAgH30eKB3uHMEbgxtCGjsa3hjqGMUU6fPv1ufQbdGo02nUV9bh1izYJ9kb2jDbH9w73ePdN9/a3/DgiuGp4gvjHuSI5I7l
    Hub65jnnZOkZB+MmBS+9LpIsnysgKkgp2CcBJ/MlCCUZJN0iJyLjIDEgDx+zHnwdOR3mG5AbbBr9GVEZvRj0Fvf4KdkS0UvRZNOC
    1PjVydZA2BfZLNrG2lPcLt3t3RPfpN/m4DThsuLS4l7ke+TD5Z7l+uYr58HqCgzOKCIvyS5eLDUr1ClHKbgn5yZ/JQ0lnCN7ItUh
    CSE4IB0fgx49Hf4cghvKGxwaUxqMGBEZxxIh7ybVzdBY0bzTvdQ31irXRdhJ2aXaMtuF3EPdDt783gTgDeHM4b7iN+NL5Fjk9eWw
    5Vvn9ObQ844Zjy34LkEukSvtKlYpmyheJ2AmNCUUJK4jdyJ1IWIggh/VHvsdSh1iHMkbGhtCGpgZ1Bh7GCwD494a0S7RgNKt1D7V
    CNeo1/TY3Nn52g3cm9wZ3obe3N9l4HDhXOLd4hnkBOSj5U/lHOdd5jbtbBAVK/AuTC7hKykrXCmJKJAnKyarJW8kpCNtIqEhlSDV
    H/QeGR5pHUAc+xvXGkYatxnbGJoYfAMy3/nQg9Gq0rPUatUD17TXPNn/2ezaGNyq3Cvepd7O3zngWOFD4hjjKeQ75N3lW+V952zm
    N+17EAUrxy5mLskrDCumKdMotCcFJpolUyTdI2kirSG5IOgfNR8CHqIdSRwQHLwaeRppGRcZGhhy/i7cHdGr0fPS7dTE1RbX/dc+
    2Sfa9No63BTdQd6x3h7gs+B84Vvi7eI35ILk1+V85Vznouaa82gZfS1zLuktYCvYKiQpOShJJ0QmQSULJDEjGyLCIT8gzR/PHvkd
    kR0XHOIbXxq4GvEYsBnfEn7vF9WM0cfRetQE1Z3Wytej2KjZVdrr223cv91W3prfNODw4PzhXeKS49zjmuU25eXmUOac6n0L0iin
    Ll8u9CsPK5ApVyiCJ2AmmyUcJKUjbCK9IcIg3B/6HgUenh1rHDMcphqNGvUYNRk6F9L5stlY0YPRmdPe1BzWbNdI2JzZWNqc2yHc
    Zd0a3gjfEOCu4PPhSuJ449LjD+U35fLm8ObF6FkGTyZHLmQugiwVK8QpfCi9J3wmfSVSJLQjhCK8Ib4g5x86HygenR1qHCccCBu9
    Gi8ZUBnvFoj5eNl40bjRjNMA1UvWQddE2IjZbtrJ2zncet0Y3jbfBuDL4M3hMOKe49fjYOUh5frmf+ZQ6jUL0CiILvwtuisIK28p
    eyiFJywmZSUGJH4jTSKgIXAgDCAAH+IdaR1WHD0cSRrfGskYXhkQEwXwkdV70bjRedRE1bvWlNek2PzZrtr624/c6t1b3nnfMeA5
    4SHikeK84+vjkOVL5Q7nhOZJ89sYHi2ILrst4yqZKvAoBSjiJu8l3SS1I0AjCiJQIScgeR9hHssdzhwwHJYbghpTGiYZ9hivA0ff
    r9F90dDS/9Tn1UjX89dy2S/actsq3BXdD97s3u3fp+Dr4TjiiuOU4wvl9uRt5m7mWOpGC7AojS46LvErAytSKYkoXic6JnUlLSR1
    I0oimiF3INgfxB40Hm4dRhz8G7MarRoQGVkZyQgp4zrSiNGb0gDVb9V71+fXP9nZ2TbbTNwv3Vzevt7z35TgteHj4VLjrOMe5QDl
    gOZc5lvqagtcKJIuLS7kK+AqainUKE0nbSZjJSwkQCMRIpchkiDdH90eHR5RHZYcmBsHG20aYxkeGd4Dbt/a0fzRI9Nx1dvVTdf7
    14vZQNqP23DcWd0x3vveIuCX4BPiQuKV45HjOuUp5a/mYeZu7xEV0Cs/LsAtCyu/KuAoZigIJ0Em1CQEJPoiEiJ3ITIglh9THi8e
    uRzBHCkbFxuNGdgZsxVm9I7XqNEB0mDUXNXk1prXuNjh2cXatNuP3OPdc96C32TgTuH34cnicuN+5BjlEuaF5qLnKwGWI1QuJC5o
    LNkq4ymJKH8nOyaHJYQkriNvIrUhtCAPICIfLh6QHbYcFxzIGmwaexkKGRsEq98E0t/RO9M61fDVhtdS2LPZd9p222ncfN3/3Trf
    I+C44OPhXuJY47bjIeU+5cLmi+Yy9+Ichy1ZLlQt6yo3Kpco6id7Js4leiS9I6ki5SH0IAIgmB9LHscdlBxsHAUbshpsGXoZAglD
    42/SzNHX0hnV2NWa1xnYmNlf2pTbQNxS3Une7t4K4NLgqeFB4pDj7eNB5U/lwOZ05gP35ByvLTsuIi0IK0kqdijbJ4UmoyV2JNoj
    nCK5Ifcg/x9QH08erB2VHCAc6Rp3GpAZOxlBBIrfCdLp0VTTHNXy1ZfXiNie2Xra+Ntt3HLdYt5C3yXg5uC74djiceM/5AHluOVr
    5mTn+AB1IxouIi5uLPsq3ClpKEgnWSZKJTkkUCNtIqEhiiDoH8weWx4DHaQcXBtKG94Z6hkRFuD0qtfO0RzSpdQ41dPWtddI2ebZ
    Etsk3Ozc8d2i3u3fROCO4cnhNeN54w7lteSD5k3mNe/BFFkrKi6eLR4rfyqUKD4oqCbeJX4kDiSkIvchICHzH24fRx7mHYEcaxz9
    GsUaghlPGXAEwd+C0v/RotMo1WfWhdeZ2LfZndq524/c791Z3orfGuBx4bXhBuNO44rkueQo5krm7Ok2C+gnLS6sLXUrkSr5KIUo
    4yYyJpIk+CO+Ih4iMyFIIIsfWR4aHpEcgxzkGi0bYRnbGRsJdePl0ibSQNNG1WfWYddp2JnZ9NrF27DchN1c3n3fDeBD4Z7hKePu
    4pbkh+QY5iPm7OkHCwgoSC6VLZErVCoIKS0o2SbvJaQk+yPOIhoi+iByIEQfeh71HeIcWxwkG/YaqRm7GUkEDeB10hzSVtO01YnW
    nNfR2LnZ9dqd2wbdtN3C3ljfQOCB4brhAOMT4+zkZOSs5s/lI+9DFIArMS5WLeAqKSqrKMcntiZ0JZgkZSOsIp8hDyEiIM8eoh40
    HfkcjBuMGw4aPRpMFj715dfs0THSotSl1SXX89cc2S/aQdt13BrdEd7W3uffq+Ca4b3iFuMW5JjkiOUT5g3nlQBFIwwuyi0GLHsq
    aCk5KGgnBSYuJfYjNSM/IhshfCCDH68euB0QHWAcdRvDGu8ZoRl4BB3gTtJ20pzTvtVi1sTXqtjx2bLa49vd3G/dud5+35jgWuEv
    4uDikOO05NPkN+Yt5tf2HhwxLXQtFC1bKtkpOSieJyQmLSVyJD8jxiI7Ib0gax8ZH/AdGR2vHH0bYBuuGT4aOgko5N3Sj9IG07HV
    L9a916nYqdn62q3bCt1B3fTec9904C7hC+Ib4ybjtuSp5Frm/+XL9iIcRy2kLcQslCraKTUoaidZJhYlNCQOI1oiPSG8IJgfwx7p
    HR8dpRyLGwsb+xmwGbAEL+CC0mXSetOb1YfW/9el2BHa2NoG3ADd9N3B3o/fs+A04YHit+LX42nkhOUL5hDnVwAEI8AtlS0oLEAq
    iyn+JzknvyUXJcsjMCMnIh4hYSBAH+MeYR17HbAbyBsfGngadBaj9R3YLtKq0ujU6tUT10rYO9mG2kPbedwE3U/eG9/j393gQ+HO
    4uPiiuRV5BnmjeXY7goUHyu2LS8tdCoxKlwonCc8JmslfCRpI7MidyHRIMcfSx8IHoYdeRzKGx4bLhoDGqkEX+CS0qbSwdMM1mTW
    Nti72DnaCtsu3ALdud343ozfseDa4LXisuI05BrkreV25Yzp0wrQJ74tYy0zKyQquijFJ4omZyW3JH8jyCLeIfsg6x8TH28eWB3U
    HKUblhtFGjIaqAnw4zjTgtJo0/fVQ9ZM2KbYUdrb2ijc6dyk3ezebd/F4OvgeuJk4i/kDOSe5VPlUumkCqwnvy2ALfwqDSqnKKAn
    oiaBJaAkbSPKIrkh3SDVHyAfWB6QHdYcGRxjGy0a/BneBHLgxtKv0gDUF9a51mvY3tgo2vbaUNwS3fbd6t6/3/LgJ+GV4oziM+T7
    477lm+XS7vQTEytnLe0sMCrsKRkodSckJkAlMSRII2oiPSHJIFsfBx+1HbQdMhxHHJsalhqTFob1X9iJ0tbSGtUu1qbXbdi12cHa
    hdui3HLdft4a3xvg4+AE4pDimOPt4/7kheWz5joAryKELVMtsivUKQopsSfYJpcl7iShI8gi0iENISIgKh+aHmQdJR3hG8obKhpB
    GskJ7uMv05TShtP11XXWWdi/2EDa8Non3Abd493p3mjfleAK4YTil+Id5O7jpuWJ5RDy6hfBK2ot3yxAKsApsSc0J7IlAyXcIzAj
    ZSI6IYUgWB9BH5kdhh2oGwYcRxqZGo4RSexN1WTS09Kd1RTW39eW2EbaztrP26bcot2u3infiODK4GLideIF5NjjweVM5T3ugRPh
    KpUt7SwxKr4pAyhyJ+YlGSUBJEMjVyIqIYwgcB8nH48dpR29GxgcXRqBGokRSuwf1ZnSB9OT1VTWC9hr2O/Z09oM3MTcwN3F3onf
    vuDd4FHiceIY5NjjquVZ5dbx/BfUKyItnCxGKoQppCdVJ9UlBSXqI/siCCIQIUkgJR+4HpEdVB20G6UbUBptGs4J8+NW09DSvtPO
    1aDWZtjP2DTa/dpB3BHd+t3z3vHft+Bj4YviM+P/47XkPOVj5tH/XCIILU4tgSv+Ka8olCelJpUlpCR7I8UihyHQIM8fPx/dHbcd
    IxxGHOMarxrSFp71nNim0t7SYtX31ZTXbtjU2YPantuR3JPdrt5O34TgsuBu4mvi9eOw45nlX+Vz7sYTvSo2LZcsLSrBKfMnXifH
    JUglKCQNIzUiISFYIG8f1B6fHSMdAhzIG14aMBodBaTgQNO40mzU99UY15DYUNlh2kjbbdwW3Vre9N5A4LXg8OFX4qLj0OM45UXl
    EOlECmInUS3sLJ4qyCn6J7gnHSZDJTkkbCNlImAh0yB0H94eoB2WHesbKhyUGowa9Aki5LPT5dIo1D7W4tZY2PjYXdo923vcRN0h
    3uHe8t+44PbhheKH47jjBeUh5SXpJgqKJxAt/SyEKuMpLSiJJ0kmcSUjJB4jWSI9IeAgdx8ZH4QdFh1hHP4b+hoxGjkFq+A809nS
    XdQs1jrXVdhc2Xvabtux3FXdf97g3kLgp+Ai4nTizOOI4xflOuU57qITSiopLdssLSqrKbwnQyfRJRkl0CMEI90hZSGBIGQfeB67
    HeocVBx4G9ka0hju+g7b4NLR0iLVBNbK14nYuNlU2vPboNyy3YfeJt+L4ODgIuJu4tHjE+Re5Uzlr/oQH6osCy2GKwwqlSjMJ30m
    qCViJIEjmyKqIfwgoh9ZH7kd7x0iHF8ckRoAGzcOcOhf1MnS+NPd1cPWC9gW2SXaN9s83AzdD9733v3fheAD4uXhhONf4zXlxeQP
    7lATbCoALWwsBCp3Kdcn4ibtJekkBCTqIv4hHiH+H1YfSB4THoQcsBzdGikb4RRT8f/WE9Me07fVd9YG2OjY+dn02svb5tzJ3e7e
    ht+W4JDh1uFd4yLjCOWn5Ajrcg4bKagsySwmKmkp5ScMJ/MlyiQeJMUiOSL8IF8gaR9UHusdshzSHNsaehvFFJTxudY50xvT0NVe
    1vHX6dj02VnbyNtc3afdDd+T35XgieHG4WfjM+Mn5UXkUutODkwpzizpLF0qmyk4KAAnKSaIJCAkiyJQIvwgTCBiH2oeWh6GHNoc
    rRqbG9cRKe1y1UvTf9MT1p/WFdga2RvajtsB3JHd8N1O36rfm+C/4dfhjONp41Plt+Su8SMXuyu3LBcslylFKYwn2iatJXwk5CNp
    IuwhsSA4IPYemR65HbscNxwmG+AagwV74WjTd9OG1L/WJNff2K3ZxtqI26rcvt1B3rffEeBg4Wzh8eIR44PkpeT+5qgEhiTuLLIs
    viofKU0oBiciJv8kLiQLI00iayFRIOgfeh48HsEc8RwYG5Eb6RSD8S3XMdOI0wnWrdY52BjZLdo+2xjcMt3v3Sjfsd+i4IbhM+I6
    46Xj4eTR5KT1HhsvLIcs7ytBKQkp+ia4JlUlYiRwI3AitiFcIDEgfh6sHgEd9xxmG18bFBlk+3Xb/9Jr01TV1Naq1xvZr9nx2snb
    +9za3dHe4N894JThx+FC4zDjGOWw5EHxOxcxK3ws7ytmKSspLyeyJmAloiSDI2Mi2SGDIC8gwx56HuIcKx2aG1kbDBlo+1fbG9Ob
    01PVvNbb1/nY3NkP26jbIt3S3breyd9D4I/h4OFg41Hj5uSh5GPxURdeK2wsESxiKSgpayfmJkAluCSyI3Yi5SGQIDogdx60Ht8c
    Gh1wG6objxdp9kLZRdOb07nV2NYh2AfZAdod2xrcPt3d3ePevt+64ILhcuIV48nj4+QL5Vj60x5oLIgsTSsiKdgoDyeGJiIlbSQ2
    I1cidiFJIAQgdx5mHtsc0xwoG6sb2w7H6MzUl9MI1JPWEtfX2FXZzNp823Xcn9173o/fzt9r4VzhJOMJ48jkfuR36IUJ5CbHLIUs
    RipTKd8nyibSJeMkJyS/IuAh3SBkIEgfnh6bHS0d9ht5G3gawwA73mDTj9NE1fTWztdB2eDZBdvX2yPd+t3R3qHfguB74SLiE+Of
    47PkEuUp+oAeRyyBLD0rAClWKNgmSiYEJVckHSMvImMhXyCmH3ceIx7cHMwcOhtFG5wK6uQ51JDTUtTa1kLXNtmO2fzamduy3Mrd
    fN6T3+/fm+Gr4Sjj2+LX5IjkE/E8FyYreyzpK2sp2yjaJpImPyWIJGQjXCKTIXEgISCmHoYeBR0QHTcbrRvdDuzo5dSH0zDUr9Y9
    1yfZa9nm2pnbudy73WDeqd/p32Hhb+Ec4xDj3eRp5CXxOxcWK5QszCtSKe0o/CajJiIlXiQ+IzQihyGdIP0fwh6JHucc/BxVG1Eb
    1goD5R3UttOA1N7WfNcb2bnZG9ve2/Dc6t2Y3oDfIeB74e/hP+Nf49jkw+RF9fIa+StlLKMrVymcKBgnlCbzJDYk+SJXIoshgyDv
    H5AeJx7fHJkciRshGyQGruHw053THNW81sHXINnL2TrbEtwP3ajdz95+39jgQOFp4uPi+ONg5I3mQAQsJFssPiwNKkMpriflJqsl
    sSTNI7IiIiLTIGgg2x7kHkAdRh1wG6wbghXo8ZXXp9Pb04LW7tad2G7Zm9pr25ncgt0U3lnf9N9N4Tnh+eLx4s7kXuT08PgWGith
    LJYrQSmrKOwmeSYqJUUkOCNlInghmCCyH7ceBR4bHU0ciRuwGjEBpN7a07zTqtXT1h/YE9kv2i7bEtwx3fLdNN+Y3ybhKOHo4o3i
    aOQz5Gjq9w0pKIAs+iuJKfMoRifFJkEleySNI40ikSG4IAkgpx5fHikd2hzOG0obJgbF4STUvdNQ1T/XANgy2Q7aF9vg2x3d2d0+
    36nf0eAs4Y3i4+IE5CfkEehCCYomSyxALIEpCylMJ9AmdCW/JMEjmSLbIXMgVyDWHrYeGx1RHcYbmhsnC1nlh9TO0xvVJtfk1wrZ
    7tlA29Pb99zZ3fbeh9/l4PXgeuKP4h3k9eMg6uUNNihXLNorOynSKO8mnyYeJYkkWSN3IrghWiDdH9geQx45HZ0c1xvcGkIBft7r
    07XTxtUc12TYIdln2jvbK9wv3QDeb9+C3yHhR+Hz4qDiX+T947Dw2Ra4KkIsTysRKXAo4SYzJg0lQiQtI0QiJSF2IDsf4h6+HYYd
    4xtVHN8VRfLL18vTD9TO1lLX/dh22bHaodvF3Izdbt6+30rgOOH/4bHijePK41zm+AMeJBAsXSy8KfEoPifOJoUljyS2I5MiAyJ4
    IBAgqh6pHh0dDB3kG4gbbgaM4WXUpNN/1frWWtgv2TvaJtv721Xd4t1l34ffN+Ed4cjim+I75C3kufTMGhYrRCyhKjspBijfJsMl
    uCQAJIsiTyKVIIog2R78HkcdiB2eG+0big8T6Z3VvNP61H3Wv9cL2efZL9vy20bdnd1I30vfBuG64JziUeJi5O7j4ezdEkgpaixS
    K2spUigNJxcmzyQkJL8idSLsINIgOB9HH3cdnx2qGzUcJBOJ7dbWkdOm1JPWqNfz2OXZH9sS3FPdlN0i3zXf1eDk4MbiZuI85NXj
    0uyKEmgpYyxYK3ApZygcJ1Am7STwI7QiaiIyIbkgIx8dHzIdjx3GGyQcJROC7ZnWx9Ne1KLWutcK2cTZBNsR3A/djN2w3mrfxOD3
    4JridOIx5OjjafCRFpMqCixRKxcpNSicJvUl3CTqI9QiACL9IGYgXx+rHoMdOB3pG/8bQAt/5bLU7NPq1CvXqteM2SDaU9sW3D/d
    O97b3tPfpeCE4TjiJOPH44DkifnpHdErBCyyKnQoKyghJtAldiTuI68igyFDIa0faB8WHiseUBx1HL0ZZPwq3P3TOtQW1sLXcdgY
    2m7avNuI3LrdlN4O33vgwuBP4u3hFuSE41vqjQ0EKNArvCszKU8oDycBJkYlCCRCI+4hliGRIH8f5x6cHcUd3xsjHEIPqulN1YXU
    qdRj16jXe9kD2kTbEtzi3EzeV94h4Dfg1OHh4TrjzuMS5X3+xSA9LD8rRypdKMQnKSaBJVskiyOIIokhJiF3H6IflB0LHtobihwN
    FkbyAtj705fUt9Zj1/zYBdoG2/TbxtwJ3oPeg99K4BjhWeKY4hXk3eOy9HEabSuaK0QrhSg3KHQm3CWHJL0j+yKQISshvB/mH8wd
    EB5iHHgcShhb9+rZ99Nq1IfWd9fb2NzZytoG3Ircz92T3qXfc+AH4UbinOIK5PXjzPROGlYrgismK48oLChcJuMlmSTTI9IijyFI
    IZ8fyh/WHRQeThypHEAYIPfn2fzTY9S01p3X2Njg2bDauttx3OrdlN7K32bgQuEm4sLiteMT5Fj5px26K5Urhyo4KM0nLCa6JXQk
    ryO7Ioch/iBrH3EfqR3wHekbihwFE/Tt2tY71JbUTNe512zZ6tkT2wXc2Nw93rzeIOBB4OHh3uFl42vjAeaiA6Yj3SuJK9ApNigy
    JzcmYiU/JFAjTCKiIVkgmh+7Hv4dbR1fHPcbpQZC4mXUltSk1bHXL9jq2VLamdtz3ILdfN4d35LgzOBN4ufhz+OH43zwVBZrKpMr
    PCt6KEwogybaJZ0kpCP1IqIhRCGgH5Qf3h0kHjkcqRxCFp3yP9hT1HjUG9eC1xXZydkd2yTcwdwK3oHeHuA84Avi3OFw40HjYOdX
    CAsmuCtnK2MpayjpJigmICXfIzAjESKRIQcgvR8tHgYerhygHGkanfxz3B7UVdRX1nLXytjL2bDa4dtu3O7diN6a31LgcOH14efi
    c+OR5En+yyCvK8orGSqCKJYnFCZwJSwkdSNaIoQhfSDHH60eOR5OHXgcShvrAVHfSdRR1OLVu9eX2OzZltri29Pcq91Y3oPfh+AQ
    4QXiveKv4zPkSvmaHWcrmCuoKmQo3ydkJqIlJCSEI4EisCHQIMAfOx/wHa4dhBz8G9EGieLB1HbUvdWz12LYxdmr2s/be9zF3V7e
    UN8f4CfhyOGD4m7jqeQ2/sUggCt7K+IpiyhMJx8mRyX9I4UjDSKTIY4g7R+pHlgeIh2fHDgat/yB3GbUadSM1o3X59jg2fra9tuW
    3B3eV97O3xvglOGc4UvjO+N452wIsCXAK50rLilQKNEmDibKJO0jHCP3IYUhEyD4HyEecB6KHPwcRxa+8lHYVNR91CPX1NdK2ejZ
    RNs03AbdFt6W3iHgI+D04avhheM64wzwBxYjKpAr3CprKOYnTCbmJYAkmyOTIvEhByHZHzof7B3HHY4cShzjBlvijNRW1OfVqNdp
    2MHZdNqs25Tcst043mzfAeBO4cbh8uIw43zlRgN6I58rnSs6KW4oFScdJiYlEyQ2IwYikyEFIA8gJB49HoMcBB1oFrnyZtht1LrU
    VdfN11fZ39kv2yTc7twt3tXeHeBJ4PTh9uF+44PjKvTNGaEqYSuEKksomScxJqAlTiSVIz4ihCFuIOkf0x5BHioduxyiGtz8r9yF
    1G3Uo9aZ1y/Z1tn42s7b4NwU3nLeHOAc4MnhreGC4xXj7u/GFdEpTyu5Klwo2ycsJpwlXiSjI2oimyG2IJofIR8mHlwdmhxxG/gB
    Vt+V1IPUTNaN17bYstnV2sDbl9zm3W7e6N/635jhl+GA4zfjw++7Fa4pHSu9KiYonycTJoIlSCSmI2ciaiFzINAf3x4SHhIdoxxS
    Gsb8mtyE1HbUx9aw1x3Zv9kJ29fb5NwW3pje+98m4OXhuOF34yHjD/TEGYoqTSs0KjUoaiceJjclVCQ7IxcicCE+IPwfSR56HqAc
    8xydFgHzZNih1KnUatf016PZTtpX23HcK90e3szeL+Cr4KfhYuJA41nkvv2oIA4roitXKVgo9SbtJQAlxiM+I9ohpiG9H/EfFh58
    HpUc3xw/ENrpPdZg1IbVhtdh2ODZUNq023nck90E3q3f1t9y4VLhC+O84jLp7AxiJ6QrCCuhKMYnZiaLJXYk0iOBIsIhuiAdIBkf
    kR5GHeEcrRoK/Y3cdtSC1NPW6tdC2SzaKtsY3OzcLd6o3vffdOCq4QPiT+Od47j4th0FK48rpikQKB8n+iUtJcsjVSPxIcQh+x/3
    H0wePx6fHOocNxDY6UnWY9SQ1aTXZ9gB2nXa/Nte3MjdSt6j3+HfguGR4SfjB+Nn78gVcClOK28qGyiEJ9wlRyXgI4Mj4yGpIUAg
    +R9KHkse0RzJHBsUUe5V13TUIdWx1wjYz9lf2uHbRty43Rbej9/Q32ThiOHa4g3j2euGEUIoRiuWKj4oyifOJaQlzCOOI/4hyiE2
    IA4gkx5qHgQdoBz+FpvyHNmG1BHVZNcR2MPZ89nQ2x3c5d3f3ZXfrd8U4Vvh4+L/4sfrhBH1JzgrKyo2KHwn7SWWJb0jsCPfId4h
    ASDyHzwefR7BHKYc6xM/7rjXftS01YfXd9jx2U/a3tsg3MHdDN6W37rfYuFg4UXj/eJo758VZSkGKwoqIig/J/IlJiURJFkjFyJo
    IUAg4B9oHj4ehhy9HAkMZ+a11QXVwtUO2L3Y59nY2s3b3dyj3dHee99e4GbhC+Ie42PjxPjWHOkq3SrnKbMnCicLJhUlCCT2Ihwi
    0yCWIB0fwh6KHRIdwRtFAgTgjNQd1U/WSdjg2EzaDNsX3B/du91N31bfHeEM4fzidOL95rMHCyUvK+gq9SiVJ8omYyW8JGMjUyKv
    IXUgVSCsHqMeuByOHdoTw+591/jULNXV1yLYutm12o7byNyO3ajeVt9C4BbhveEU4+7isvNOGY4q0CqGKrknkyehJT0lCyTvIjUi
    5yD8ICUfNR94HU0dBRxiAurfxNQS1UPWbdiZ2IPaCNtB3P7c89003zLfPuG24EHjYOIw6WkMKSflKrcqtyiWJ2YmQiWPJE8jqSJi
    IbcguR+hHmge6RzsHPQLpOZq1VjVg9Vd2ILYNNqn2vPbOt143UTfK98o4b3gq+KB4hnl0gK+ImUrxSpRKXYnwiaLJdMkiCOvIuIh
    miBFIJMeHB/DHF8dzRPr7k7X8tRi1ezXgtjh2YbaoNus3GfdE98c33ng2OAq4o/i6+OO/RcgGyvLKm4paCcNJ1ol8yTBI+YiAyKT
    IGQgvx7/Hr4cjx3vE/PuQNcE1UTV9Nc12O3ZnNqC2/7cTN3o3hXf8OCe4HDij+IG5aACpiI7K7QqISldJ44mhSXEJH0jlCL0Ibkg
    6x+HHqoevxwSHSIQtOpQ1grVUNUs2HDYB9px2t/b9Nxg3RDfKt8m4Zvg+uI94uvoWQzZJs8qgiosKF8nHSZfJTMk/yKPIishzSBJ
    H88emB0uHd8bcwLh3+3UPNVt1kDYy9hs2vzafNwf3e/dIN+o3w/hSOHs4rriwvMCGTAqlioYKqknRSeoJfokwCPDIkIipyCFINge
    Cx/fHFYdkBZ489XYCdUK1Z7XQtig2YbaidvN3Czd6t4D367geOCJ4lzim+Z7B9ok4iqdKlAojSdPJiklSiQtI7YiSiGJIDwf+B7J
    HSwd0BtdAuff1dQc1YfWNdgy2XfaGduM3PXcLN4G3xrg7OBq4dXiCuNJ+JEcvyp2KsUprSe9JkolwiSLI6Qi8SG2IHwgeh6aHt8c
    Rh1tEHfqP9Y+1ZDVFthW2E/aw9oJ3PTcot0N3xvfB+HX4MXiDOIl7wgVdCmjKkQqqCcnJ4Ml9CTBI8MiMyK/IKkgvx4PH9AcmB0e
    FMnucdc31SrV/9do2PbZutra2+Dce93o3une/OCt4NTiGOKr68wQKiiYKooq3CeCJ7ol6iQlJO0iVCLKILog0x7rHhkdrx32Fo/z
    Ctk81QPVndcv2N/Zxtqo273cPN3X3vLe2uCz4ODi/eF668wQISiOKmQquidlJ4wl8STOI9kiWyK3IL0guh70HsMcgB0gFPPup9c8
    1WbVEthp2C7ap9oH3BPdo93+3vreDOGv4LDiZOJm7wkVMylbKhIqhicCJ3kl9yS4I6UiEiKPIG8g2R4EH+gcVR2MEMfqnNZc1cXV
    Sdi42FTa1Nr+2/PcCN7Y3ozfyOAM4ZXiyOL592ccRypmKjYpIieoJl8ljSRqI4AifSGkILofOB8cHlkdQxzgAh/gJtUv1ebWbthh
    2YfaX9uf3Cfde9743lngReBQ4gXiN+YzB7skfCqGKjcoTifpJSAl8SPtIqgi6iDgICgfTh8aHbYdMxel8zbZRtVS1czXbtgH2q7a
    8dvP3ITdBt8j37/g2eCZ4k7iBvPUGMgpUiqhKWknyyY+JdIkdiOYIpsh3CDZH94ePR5wHVkctAIG4F7VSdX41k7YeNmV2mDbkNw2
    3Yje2t6w4GzgWOL34YPoAwykJk8qTCrAJ0cnryUCJfsj7SJdItoguiDMHiIfFB2NHa0Qruqj1mXV8dVE2LbYZNr72iTc3Nz63d/e
    3N+Z4J3h8uFw5A8CZCKFKpgqJSh8J+slPSVHJAgjgSK6INYg9h5EHwYd4h1PFCnv4tdD1a7VDNie2CTa3Nrs2+Lc990M37DfieCa
    4UfiWOPN/IsfXiqHKqsoeidCJh0leCQ2I5ci9yDzIBofYR9KHdAdSxfb81XZEtWk1cLXndgt2tDa69u/3PHdq96j34ngPOEZ4jjj
    yPyEH14qbCpoKFUnHyYYJWEk5CKnIvEg8SD/Hisfkh3pHX8UKe8D2BHVwtVX2MHYa9rh2jLc2Nwq3p/e7N9m4IDh8+Eq5DUCTSJw
    KnEqJCggJ9wlFSUbJAQjYiL0ILkgDR9BH3UdvB3UEOvq3tZa1QHWeNjx2JTaAttb3L3cSN7P3gvgf+Ct4eThIuZBB3ckbyoeKtkn
    VCekJQ4lyyMeIysiIiFjIEUf6h5zHVwd+Qd648DVitXZ1obYVdne2ljbqtwx3ZneEt+B4KLgQeIk4lLrmhC8J2cq/ClsJ0knOCUN
    JXQjEiO6IR0hAiAVH2Qe1R2ZG7f94N101afVpNeW2ATay9rx26nc0t2f3nTfpOAa4UPii+LD91wcHCozKhwpCydjJugkgSQvI5Qi
    YiHbIFofHR+sHa4dSBH36h3Xm9U+1svYF9nt2g7bvdzb3IPezd5P4HfgCOIx4iXoKwwtJqAqBSqnJx4naCUwJX4jFSOiIVoh3x+D
    H2cesh24G9f9w91U1dTVxNfq2O/Z3doA3NfcAN6C3rXfZOBJ4QfiQ+Pn/IcfTipJKmoo5iYyJvokUyQCI0ciSyF4IH4f9B6+HRkd
    SQi34+TVgtUR1+PYotni2obb6txP3bveFN+O4MLgNuJt4tXy6BihKV8qOSkjJ5cmGiWRJCAj3SJHIQ4hbx9dH7MdvR1CEdTqQdeo
    1XHWqNg22QDbD9vB3PvclN7n3k3gtOAr4ifilu4GFYYoTyqRKTIn2ib8JNUkECPiIk4hDiFqH2gfvB28HcsUEO9W2G3VGtaD2N/Y
    o9oQ25/c3Nxw3sPeUOCE4DfiGeJk7v8UfCgtKl8pHCe2JskkkiT2IskiQCHzIGkfLR+fHbMdUhHP6jbXetUv1pDYFtnN2iTbvNwX
    3abe395V4NbgEOJc4o3yvxhaKU0qIikPJ24m0yRmJBIjkSIEIc4gMB8wH5AdgB0ZDQnnX9Z+1b7Wqthl2czaeNui3HXdYt5X31vg
    GuHR4djiY/wcHxUqOSoqKAYnvSXpJMkj9yLcITkhFyBbH38e0x3ZG+H95t2b1bDVvteQ2C/a39ou3HjcB96X3hLgQODN4cHhvefN
    C+ElQCrNKXwn8yYiJdUkUyMYIzYhJiGGH2If2B3jHQ8VKu9o2I7VNdZF2NrYutrs2o7cC9253sveSOCM4O/hOOJ48r8YGikfKhAp
    Nid5Jg8layQRI14iHiGRIHcf3B7YHcgcPgNu4AHWq9W5147YCtq42g3c4NwI3qHeqt844FjhAuKK5TIHBSRBKgkqtidXJ1UlNyUy
    IycjZCGEIcUfpR8ZHv4dQxUk77XYjdVz1mLYP9mo2ifb2dwB3Xzext5i4Ifg+uE94o/3EBymKUMqgyg1J9clPyXbI24jBiKmITYg
    qB+DHhIelxq2+OzbddUd1kjYBtmY2v7antyl3IfeRt5R4CbgIOLY4UPu7RSGKHkqMClDJ3YmLyVYJF4jWiKAIbkg1R/1Hs8dPB1c
    A/HgmdX/1ZPXAdki2tbaPNyG3FbeQN4n4OffCuLG4anqYhArJ0QqnCk5J4kmPSVcJEwjjSJwIcwgwB9CH9kdlR01CPvjJNbh1RTX
    EtnI2fDa+Nur3PrdHt71393fveFr4frqBxBLJ+spbykWJ4ImASVTJEwjQyKkIXIg4h/AHk4etBw6A8Tgw9UL1l3XBNnv2RzbCdz9
    3AXent7q3/vfyOGM4X/uTBSoKKEpVSneJoQmwyRAJFEjKCKhIQ0gECBPHnceoRta/tPd0tX61cPXGdn32V7b/ts53d/d2d7C30zg
    tOHY4Zny8heEKXgpRymXJoYmviQCJDkjGCK9If4fTiDeHcoekheg9L/ZHtYB1mzYMtlz2orbIty33ePdi9933zLhXuHf4qL8+h4n
    KoQpjCh6JggmbyTZI4YiuyEwIZMfqB92HVIeChHh64bXzdbQ1pDZwdll22jcBt2R3ozep+AQ4HPikuGT6D0LMyUtKesoiyawJYMk
    TyOVIkch/CCCH2wf7x12HSkcLAPf4fXWSteg2FjaB9uP3CbdbN4Q3x7g3OB64driDOO4944aHyjlJ0An8yRvJPQiKCJhIU0g0x9G
    HpAeXxzrHFEQmeww2SXYWtj22nLb4dy13W3ev9/438PhZeGM487iJewDD/QkQScfJ5gkEiSSIvIhGSHUH5MfzR0eHjwcmBw8GNb5
    NN7W2L7YFtv+2yfdHN6h3h7gV+A74sPhuuNM44TnzgUSIagmdiZAJD0jTCI3IZkgNR8AH2EdcB37G+gbjRl4/gXhmtnm2W3bsNyC
    3areTt+q4C/hWuLA4tjjWuR95cb8/RvuJZUlVCSyIhUi3SA9ICkfPB5sHaYc/RsRG7kamAcB57vautqE24/d2d1L39TfDuHY4ZPi
    hOP+4z/lh+Va+G8Y5SSsJLsj+SFuITcgqR+GHs0d6hwTHKMbdBoQGnAHzOd226fbd9xG3r3e8t+f4Lfhe+JL403kmeTJ5TPmbPjm
    FwYk5SMgI2Ah2SBwH9ge9h0jHUccaxsJG+YZfBmNB1joWNxY3DDdFt933+PgZ+Fm4vziIOSV5HXlOOYP5/j8Aho1IysjAiJ3ILkf
    vh4LHh0dZhxuG/Ua9RmSGXEY+gIM5vHc+NyA3sjfc+B/4QziXeO049/k9ORv5mnmmOgTAcgbeCJVIsYgtx/2HuIdQh0WHPgbgRql
    GgkZNRmQFZn6g+LM3efd3d+d4JDhV+IO4zTkVOTb5aflfOf65nvsIAmQHokhiCF3HxQf5B0WHXQcaBsRG50Z+BkTGKoY1BBD85bg
    897c3hPhXOGz4j3j5ePi5EflseaT5j7o0Odb9d4SQiCkIB8gTB7uHbscKRxuG3oaARrrGIwYjBdpF9UGUerK33bflODh4YDiouMW
    5DrlVuWs5sTmZegK6ELrswRuG+Qf2x/uHX8dlBzGGysb/hnsGWQYmRjFFmgXOxDp8wDiYeCX4H/ivuLT44PkV+UQ5o/mqefo5yXp
    SOkz+bgU7R4YHwcewRxeHGQb2hq5GWMZRRgfGLsWqhbiFPL+AucY4SLhf+JO4yjkEOV85cfmy+Yo6Bfos+lP6VLweQt/HFEe9R1B
    HAEcyhpoGogZthhLGGUX3xb7FaQVYgYB7Ari6uHL4jvkh+S+5QLmJueA56DomOgA6uLp7eyhBIYZ2B2KHfEbXxtwGtMZKRk9GPYX
    xRazFmYVlBVzDMTxpuOs4gTj2OQL5Vfmb+ak5/LnA+k56T3qqOoh7PwANhcOHdEcixuTGtQZExmiGK8XMBcwFjcW5BQIFbkO/vQd
    5WLje+Nt5ZrlF+cd5z3oZeh86cfpp+ou65ns2QBcFjgc9hutGsUZ9xhJGOYXCReoFqkVWhVYFFcU4wtp8h/lMORu5GDmZ+bZ5+bn
    C+kj6SrqeOpc677rKu3WAOMVfxtIGzgaJhltGKoXPBdNFgYWHxXbFNsTyhO3C87y3OXy5EvlHucz54PoZOit6cTpA+sO6xrsOey6
    7goEsRbEGmkaKRlwGI8X9xZYFssVUBVnFC8UORMeE8cIuPAW5r3lP+a65+TnM+k96WbqVOq/66nruuzX7ELyugkMGOcZYBnoF7AX
    khZlFjsVKxUiFOATFBPYEmgRNv+O62bmh+bU56foJenP6VHqDeub6zrsnOxV7aztWPp5EKsY+hgtGNwWmRatFXgVchRdFDwTPRMe
    EkIS0gyD9uXoQOd55xLpS+lb6nbqguum65Hs1+zU7djtFvCkA7YUQRgYGMgWThZ6FRIVRhT9E0gT0xIXEpIRCBFGAk7u/Oci6A3p
    9Oly6hzrg+tf7KDsbu207avuwu4H+I8NGxeMF+QWohWIFVcUYRRPEykTQhIvEjIRJREdDBz3QOrD6CjpkOqt6sPrvuu17Ors6O35
    7e/u9e5X8hIGfhTNFooWLBXlFPUT3hPhEp8S8xGlEfMQsxBuDzn/D+536Y7ps+pW6wTsYuwU7X3tHO6N7hvvju8f8Mz9JhDpFfEV
    EBUtFKoTIxOtEiESrRHvEKEQChDVD7sEnvGG6k3qD+sN7GfsMO197TTuYu5D72DvMvBN8NL4VwzLFEQVwhSZE1wTbRJIEmARXxF2
    EFUQdw9+DzYJyfXo6yHrbeuy7Nvs0e3m7b3u0u6+79bvoPDK8PX2/wm2E3MUHRTiEsIS0xG0Ec4Q2hDKD84PBw/xDocKMvgR7cLr
    Iew/7XjtYu5w7lvvZO9I8GXwKfE68TL3mwntEqkTSBMwEgQSHxEZESAQHxBHDyIPbQ5dDmMIe/ZO7X3s9uz/7TDuGe8g7w/wJfAA
    8RDxwPHM8Zf3LQlBEvwSmxKlEWcRjBCGEJgPdg+wDp0O4Q3gDSEI3fYT7lvtrO237ufuuO/N75rwyPCE8bjxTPJo8rT5kwrJEUIS
    0RHaEJ4Q2Q+qD+IOyw4EDggOUg02DQ4GnfV07g3ud+5r78DvSfCv8DTxivH+8WDyuvI68yn+2wxQEXsRrBAZEJgPPQ+6DloO2Q2a
    DQsN0Az6C3X/PPLY7sruq+8k8Mrw6vCm8evxc/KT8jrzUPPn9HYCRg7BEK8Qvg9rD8MOog7kDbsNDg0IDWoMUQzgCZX7QfGY76zv
    sPDe8J3xt/Fo8ozyOvM88+Tz+/PC+MwHVw/4D58Psg6fDu8N1A0PDfUMUgxODK4LrQtYBe72p/BR8NHwgvHO8T3ymvIF83jzuvMq
    9FT0IfVJADoMPQ84D1kOCw5xDVANtAyGDP0L5gtHC0ALBgnj+3zy/vAn8QbyOPLw8vvyovO78170VfTv9Pv0Z/kFBwAOkw5DDoEN
    PA2gDH8M+QvDC00LKAuiCo0KQAOK9tzxufFT8tTyPfOe8/7zQfSr9OL0WPV29c729QHKC9cNzg3oDMYMKQwRDF8LTwvLCp4KGgon
    CjcH3vpl82vyp/KA87TzMfRK9Nj0GvV19bT1/vVp9pL+sQn8DCUNeAwdDI0LVQv1CrQKTAolCqkJlwm2B3L8f/Qt8z3zFPQn9OT0
    8PRn9Yf1HvYh9qX2o/ax+z0HEwx5DAMMgQs3C9AKfgozCuEJmwlWCQkJdwip/1T25/Ps85r02fRU9WT1+fUH9pD2m/Yf9yz3vvqh
    BTALvAtsC8oKkwouCvgJpQloCQAJ3wiXCDMIEwGd96/0ovQh9ZD16fUW9n72mPYY9yr3o/eh9wv7PQWACu0KugoLCtwJfglGCQAJ
    wAiUCC4IEAhwB7f/cfdU9VD19vUz9qv2x/Yt9073qffK9y/4MPhX++oE0wk5CgwKdQlGCeMIswhkCCsI9werB4MH8QbK/wX4HPYX
    9qj25/ZL92r3y/fs90f4Wfi2+NL4n/x6BU4Jhgk8CcIIiwg8CAUIzAeCB1sHFQf6BhIGo/4a+ND21/Zm94r38/cR+GD4jfjJ+Aj5
    LvmD+fz+fga9CMwIUggUCMQHnAdTBycH4gbHBnUGZgbNA+T71feC96/3MfhP+Kb4xfgH+Tz5Yvmv+b75k/obAfUGEQgWCIYHcQcO
    B/oGsQaNBlYGIgb1BccF1AHT+k/4O/iN+N/4D/lP+Xj5rfnh+QH6R/pS+p/8fgMgB1YHQge8BrQGXQZGBg0G1wXABW0FdwWjBAn/
    4PkC+e74bfmK+cz5/Pka+mT6Z/rF+rb6QPsFAGAFogajBkYGDwbpBakFlwVTBT0FAQXqBL0EeQHP+6n5tvnS+T76RPqT+qb60/oH
    +xj7Y/tX+079xALWBeMF6QVuBWwFJQUEBe4EpQSxBE0EdwRjA5n+1Ppk+mL6xvrk+gz7Q/tH+5n7hvvn+8r7d/yuAIsESgU6BfUE
    vgSkBG0EaAQnBCIE6APZA6gDhgBd/AL7F/tB+4j7lPvQ+9v7Cvwm/ED8bvxy/Ov++gKaBIcEbwQmBBUE6QPQA7QDhAN/A0EDTgN4
    AZf9yvvL+9r7IPw0/Fn8efyH/Lz8vfz9/O38O/7TAcgD3gPSA48DfQNYAzsDLgP7Av4CvgLSAu0Br/6k/Hf8ffy9/M388fwN/Rn9
    R/1D/X/9b/1A/isBCAMuAygD8QLfAr8CpgKaAm0CcgI+AkoCwwFE/2D9I/0n/Vj9bv2I/aD9qf3V/dD9//31/Wv+oABKAoICfwJV
    Aj4CJwIPAggC4wHiAbwBwwFeAXP/Af7U/df9/v0Q/iP+Of5C/l7+Y/6D/nv+1v51AK0B0wHOAasBnAGMAXoBcgFYAVYBOAE9AfMA
    n/+g/oX+i/6l/rT+wf7Q/tr+7v7v/gv/B/8//0kAEAEiARwBCQH6AO8A4wDZAMkAyACyALMAiwDM/0H/Mv85/0r/Vv9h/2n/cP98
    /4H/kP+Q/7b/LABzAHYAbgBiAFoAUQBLAEQAOwA2AC8ALAAaAPD/3v/h/+f/7//0////AQABAAEAAQACAP//AAAAAP////8AAAEA
    AAD9//3/AAAAAP////8CAAIAAAABAAEAAAAAAAEAAQACAAAA//8BAAAA/v/+/wAA//8AAAEA/////////v////7///8AAAAAAAAB
    AAIAAQAAAAEAAQAAAAIAAwACAAEAAQABAAAAAQABAP//AAABAAAAAAD///7////////////+//7///8AAP///v//////AAACAAEA
    AQAAAAAAAgACAAAAAAABAAEAAQABAP////8AAAAA/////wAA/////wAAAQABAP7///8AAAAAAAAAAAEAAQD/////AAAAAP////8A
    AAAA//8AAAAAAAAAAP//////////AAABAAEAAAABAAEAAQAAAAAAAQACAAEAAQABAAAA/////wAAAAAAAAAAAAAAAP//////////
    AAAAAAAAAAAAAAAAAAAAAAAAAAABAAAAAAAAAAEAAAAAAAAAAAAAAP////8BAAEA//8AAAAAAAAAAAAAAAAAAAAAAAAAAAEAAAAA
    AAAAAAAAAAAAAAAAAAAAAAAAAP////8AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
    AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
    AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
    AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
    AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
    AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
    AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
    AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
    AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
    AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
    AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
    AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
    AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
    AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
    AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
    AAAAAAAAAAAAAAAAAAAAAAAA
"""

dino_jump_sound = None
try:
    if not pygame.mixer.get_init():
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=1024)
    pygame.mixer.set_num_channels(32)
    jump_audio_bytes = base64.b64decode(DINO_JUMP_SOUND_B64)
    dino_jump_sound = pygame.mixer.Sound(buffer=jump_audio_bytes)
    dino_jump_sound.set_volume(0.65)
except (pygame.error, ValueError, RuntimeError) as audio_error:
    print(f"Audio unavailable; jump sound disabled: {audio_error}")

# ============================================================
# EMBEDDED BOSS AUDIO (WAV/OGG encoded as Base64 - เว้นว่างไว้ใส่เอง)
# ============================================================
BOSS_SOUNDS_B64 = {
    # --- WEMMBU ---
    "wemmbu_normal_hit": """""",       # เสียงตีปกติต่อ 1 hit
    "wemmbu_revive": """""",           # เมื่อตายเกิดใหม่ (เฟส 2 เลือด 500)
    "wemmbu_skill1_jump": """""",      # ตอนระหว่างที่ Wemmbu จะกระโดดขึ้นไปบนฟ้าของสกิลแรก
    "wemmbu_skill1_fall": """""",      # เสียงตอนที่กำลังจะลงมาตีผู้เล่นของสกิลแรก
    "wemmbu_skill1_damage": """""",    # เมื่อ Wemmbu ทำความเสียหายจากสกิลแรกใส่ผู้เล่นได้
    "wemmbu_obsc_summon": """""",      # เสียงตั้งแต่ตอนเสก obsc ถึงก่อนระเบิด
    "wemmbu_obsc_explode": """""",     # เสียงระเบิดทำดาเมจของ obsc

    # --- LORD DOLDEMORT ---
    "doldemort_skill1": """""",        # สกิล 1 (Avada Kedavra)
}

# สกิลที่ 2 ของ Doldemort (NPRMA) แบบสุ่มเสียง (ใส่ Base64 ได้หลายเสียง คั่นด้วยลูกน้ำ)
BOSS_RANDOM_SOUNDS_B64 = {
    "doldemort_skill2_pool": [
        """""",
        """""",
        """""",
    ],
}

boss_sounds = {}
boss_random_sounds = {}


def _load_b64_sound(b64_str, volume=0.75):
    cleaned = "".join(b64_str.split())
    if not cleaned:
        return None
    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=1024)
        pygame.mixer.set_num_channels(32)
        audio_bytes = base64.b64decode(cleaned)
        snd = pygame.mixer.Sound(buffer=audio_bytes)
        snd.set_volume(volume)
        return snd
    except (pygame.error, ValueError, RuntimeError) as err:
        print(f"Failed to load boss sound: {err}")
        return None


for _key, _b64 in BOSS_SOUNDS_B64.items():
    boss_sounds[_key] = _load_b64_sound(_b64)

for _pool_key, _b64_list in BOSS_RANDOM_SOUNDS_B64.items():
    loaded_list = [s for s in (_load_b64_sound(item) for item in _b64_list) if s is not None]
    boss_random_sounds[_pool_key] = loaded_list


def play_boss_sound(key):
    snd = boss_sounds.get(key)
    if snd is not None:
        snd.play()


def stop_boss_sound(key):
    snd = boss_sounds.get(key)
    if snd is not None:
        snd.stop()


def play_boss_random_sound(pool_key):
    pool = boss_random_sounds.get(pool_key)
    if pool:
        random.choice(pool).play()

# ============================================================
# CONFIGURATION
# ============================================================
WIDTH, HEIGHT = 1100, 700
FPS = 60

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Dino Runner: Roguelike v5 - Classes & Side Bosses")
clock = pygame.time.Clock()
font = pygame.font.Font(None, 20)
small_font = pygame.font.Font(None, 16)
big_font = pygame.font.Font(None, 48)

WHITE = (245, 245, 250)
BLACK = (20, 20, 25)
GREEN = (40, 180, 80)
PURPLE = (150, 40, 220)
RED = (220, 50, 50)
BLUE = (60, 140, 255)
YELLOW = (255, 220, 50)
ORANGE = (255, 135, 55)
PHASE_TWO = (245, 75, 95)

DINO = "dino"
ROGUE = "rogue"
BOSS = "boss"
GAME_OVER = "game_over"
CLASS_SELECT = "class_select"
UPGRADE = "upgrade"
mode = DINO

APP_MENU = "menu"
APP_PLAYING = "playing"
APP_PAUSED = "paused"
app_state = APP_MENU

# ============================================================
# DINO RUNNER
# ============================================================
GROUND_Y = HEIGHT - 110
dino = pygame.Rect(80, GROUND_Y - 50, 40, 50)
velocity_y = 0.0
gravity = 0.8
jump_power = -15
on_ground = True
obstacles = []
spawn_timer = 0
score = 0
speed = 6
portal = None
next_milestone = 100

# ============================================================
# ROGUELIKE PLAYER
# ============================================================
player = pygame.Rect(380, 230, 36, 36)
player_base_speed = 240.0
class_hp_bonus = 0
player_hp = 100
max_hp = 100
base_damage = 10
damage_bonus = 0.0
crit_chance = 0
potions = 0
kills = 0
attack_cooldown = 0.0
damage_cooldown = 0.0
attack_range = 85
attack_visual_timer = 0.0
player_hitstun = 0.0
player_slow_timer = 0.0
last_move_angle = 0.0
healing_active = False
healing_elapsed = 0.0
healing_duration = 1.20
healing_start_hp = 0.0
healing_amount = 0.0

# Mana & Knight combo state
max_mana = 100.0
mana = 100.0
mana_regen = 6.0
knight_combo_step = 0
knight_combo_timer = 0.0
knight_post_combo_slow = 0.0  # retained for old checkpoint compatibility; no longer used
knight_lunge_timer = 0.0
knight_lunge_direction = (1.0, 0.0)
knight_shield_cd = 0.0
knight_parry_timer = 0.0
knight_parry_cd = 0.0
knight_parry_triggered = False

# Vulleye state
vulleye_s1_cd = 0.0
vulleye_s2_cd = 0.0
vulleye_ult_cd = 0.0
vulleye_s12_uses = 0
vulleye_ult_unlocked = False
vulleye_ult_waves_left = 0
vulleye_ult_wave_timer = 0.0
vulleye_ammo = 10
vulleye_max_ammo = 10
vulleye_reloads_left = 8
vulleye_reload_timer = 0.0

# Assassin & Wizard state
assassin_invis_timer = 0.0
assassin_skill_cd = 0.0
assassin_guaranteed_crit = False
assassin_shadow_cd = 0.0
assassin_shadow_active = False
assassin_shadow_sink_timer = 0.0
assassin_shadow_timer = 0.0
assassin_shadows = []
assassin_shadow_boss = None
class_history = []
wizard_skill_cd = 0.0

# Stamina, sprint and dodge-roll state
max_stamina = 120.0
stamina = 120.0
sprint_drain = 6.0
stamina_regen = 22.0
dash_cost = 11.0
dash_timer = 0.0
dash_recovery = 0.0
dash_invuln = 0.0
dash_direction = (1.0, 0.0)
space_down = False
space_hold_time = 0.0
sprinting = False

# Class / checkpoint progression
selected_class = "Knight"
class_gate_open = False
checkpoint = None
upgrade_gate_open = True

# ============================================================
# DROPS / PROGRESSION
# ============================================================
drops = []
next_heal_drop = random.randint(5, 7)
next_buff_drop = random.randint(10, 15)
buff_types = ["damage", "max_hp", "crit"]
rogue_elapsed = 0.0

# ============================================================
# MONSTERS & PROJECTILES
# ============================================================
monsters = []
projectiles = []
monster_spawn_timer = 0.0
max_monsters = 5
next_population_milestone = 25

# ============================================================
# BOSSES
# ============================================================
boss = None
next_boss_kill = 75
boss_flash = 0.0
bosses_defeated = set()
spell_clash = None
class_skill_effects = []

# ============================================================
# EFFECTS
# ============================================================
critical_effects = []
floating_texts = []


def draw_text(text, x, y, color=WHITE, selected_font=font):
    image = selected_font.render(str(text), True, color)
    screen.blit(image, (int(x), int(y)))


def menu_button(label, rect, mouse_pos, selected=False):
    hovered = rect.collidepoint(mouse_pos)
    fill = (75, 95, 145) if hovered else (48, 58, 88)
    if selected:
        fill = (75, 105, 125) if hovered else (45, 78, 100)
    pygame.draw.rect(screen, fill, rect, border_radius=10)
    pygame.draw.rect(screen, (190, 205, 235), rect, 2, border_radius=10)
    text_image = font.render(label, True, WHITE)
    screen.blit(text_image, text_image.get_rect(center=rect.center))


def draw_main_menu(mouse_pos):
    screen.fill((17, 20, 34))
    for x in range(0, WIDTH, 55):
        pygame.draw.line(screen, (27, 33, 52), (x, 0), (x, HEIGHT))
    for y in range(0, HEIGHT, 55):
        pygame.draw.line(screen, (27, 33, 52), (0, y), (WIDTH, y))
    pygame.draw.circle(screen, (43, 58, 90), (WIDTH // 2, 205), 118, 3)
    draw_text("DINO RUNNER", WIDTH // 2 - 190, 115, WHITE, big_font)
    draw_text("ROGUELIKE  •  CLASSES  •  BOSSES", WIDTH // 2 - 185, 180, (165, 185, 220), small_font)
    start_rect = pygame.Rect(WIDTH // 2 - 125, 330, 250, 58)
    quit_rect = pygame.Rect(WIDTH // 2 - 125, 405, 250, 52)
    menu_button("START GAME", start_rect, mouse_pos, selected=True)
    menu_button("QUIT", quit_rect, mouse_pos)
    draw_text(
        "WASD: Move   |   SPACE: Jump / Dash   |   ESC: Pause",
        WIDTH // 2 - 220, HEIGHT - 55, (175, 180, 200), small_font
    )
    return start_rect, quit_rect


def draw_pause_menu(mouse_pos):
    shade = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    shade.fill((8, 10, 18, 190))
    screen.blit(shade, (0, 0))
    panel = pygame.Rect(WIDTH // 2 - 190, HEIGHT // 2 - 170, 380, 340)
    pygame.draw.rect(screen, (25, 30, 48), panel, border_radius=16)
    pygame.draw.rect(screen, (150, 170, 210), panel, 2, border_radius=16)
    draw_text("PAUSED", WIDTH // 2 - 90, panel.y + 35, WHITE, big_font)
    resume_rect = pygame.Rect(WIDTH // 2 - 125, panel.y + 135, 250, 52)
    menu_rect = pygame.Rect(WIDTH // 2 - 125, panel.y + 205, 250, 48)
    menu_button("RESUME", resume_rect, mouse_pos, selected=True)
    menu_button("MAIN MENU", menu_rect, mouse_pos)
    draw_text("Press ESC to resume", WIDTH // 2 - 82, panel.bottom - 28, (175, 185, 205), small_font)
    return resume_rect, menu_rect


def distance(a, b):
    return math.hypot(a.centerx - b.centerx, a.centery - b.centery)


def add_text(text, x, y, color=YELLOW):
    floating_texts.append({
        "text": str(text), "x": float(x), "y": float(y),
        "life": 1.0, "color": color
    })


def point_segment_distance(px, py, ax, ay, bx, by):
    abx, aby = bx - ax, by - ay
    denom = abx * abx + aby * aby
    if denom == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * abx + (py - ay) * aby) / denom))
    cx, cy = ax + t * abx, ay + t * aby
    return math.hypot(px - cx, py - cy)


CLASS_DATA = {
    "Knight": {
        "damage": 10,
        "speed": 216,
        "range": 64,
        "hp": 140,
        "color": (55, 62, 78),
        "desc": "Black Armor / Poise Break / Shield Bash",
        "crit": 5,
    },
    "Vulleye": {
        "damage": 10,
        "speed": 248,
        "range": 145,
        "hp": 95,
        "color": (95, 210, 145),
        "desc": "10 Knives / Ricochet / Blade Storm",
        "crit": 12,
    },
    "Assassin": {
        "damage": 12,
        "speed": 300,
        "range": 88,
        "hp": 85,
        "color": (190, 75, 115),
        "desc": "Fast / Invisibility / Shadow Split",
        "crit": 15,
    },
    "Wizard": {
        "damage": 11,
        "speed": 240,
        "range": 145,
        "hp": 90,
        "color": (160, 105, 245),
        "desc": "Arcane / Spell Clash Counter",
        "crit": 8,
    },
}

CLASS_ORDER = list(CLASS_DATA.keys())
class_pads = []
for i, class_name in enumerate(CLASS_ORDER):
    col, row = i % 2, i // 2
    class_pads.append({
        "name": class_name,
        "rect": pygame.Rect(275 + col * 450, 185 + row * 225, 100, 100),
    })


def apply_class(class_name, preserve_progress=True):
    global selected_class, base_damage, attack_range, max_hp, player_hp
    global player_base_speed, class_hp_bonus, crit_chance
    if class_name not in CLASS_DATA:
        class_name = "Knight"
    old_hp_ratio = player_hp / max_hp if max_hp else 1.0
    if selected_class != class_name and selected_class in CLASS_DATA:
        class_history.append(selected_class)
        del class_history[:-3]
    selected_class = class_name
    data = CLASS_DATA[class_name]
    base_damage = data["damage"]
    attack_range = data["range"]
    if not preserve_progress:
        crit_chance = data.get("crit", 5)
    player_base_speed = data["speed"]
    if not preserve_progress:
        class_hp_bonus = 0
        max_hp = data["hp"]
        player_hp = max_hp
    else:
        max_hp = data["hp"] + class_hp_bonus
        player_hp = min(max_hp, max(1, max_hp * old_hp_ratio))


def save_checkpoint():
    global checkpoint
    checkpoint = {
        "player_hp": player_hp, "max_hp": max_hp, "base_damage": base_damage,
        "damage_bonus": damage_bonus, "crit_chance": crit_chance,
        "potions": potions, "kills": kills, "max_monsters": max_monsters,
        "next_population_milestone": next_population_milestone,
        "next_boss_kill": next_boss_kill, "selected_class": selected_class,
        "stamina": stamina, "mana": mana, "class_hp_bonus": class_hp_bonus,
        "next_heal_drop": next_heal_drop, "next_buff_drop": next_buff_drop,
        "rogue_elapsed": rogue_elapsed,
        "vulleye_s12_uses": vulleye_s12_uses,
        "vulleye_ult_unlocked": vulleye_ult_unlocked,
        "vulleye_ammo": vulleye_ammo,
        "vulleye_reloads_left": vulleye_reloads_left,
        "class_history": class_history[:],
    }


def restore_checkpoint():
    global player_hp, max_hp, base_damage, damage_bonus, crit_chance, potions
    global kills, max_monsters, next_population_milestone, next_boss_kill, stamina, mana, class_hp_bonus
    global boss, monsters, drops, projectiles, mode, class_gate_open
    global next_heal_drop, next_buff_drop, rogue_elapsed
    global attack_cooldown, damage_cooldown, attack_visual_timer
    global player_hitstun, player_slow_timer, healing_active, healing_elapsed, dash_timer, dash_recovery, dash_invuln
    global knight_combo_step, knight_combo_timer, knight_post_combo_slow, knight_parry_timer, knight_parry_cd, knight_parry_triggered
    global vulleye_s1_cd, vulleye_s2_cd, vulleye_ult_cd, vulleye_s12_uses, vulleye_ult_unlocked, vulleye_ult_waves_left, vulleye_ult_wave_timer
    global vulleye_ammo, vulleye_reloads_left, vulleye_reload_timer
    global knight_lunge_timer, knight_lunge_direction, knight_shield_cd
    global assassin_invis_timer, assassin_skill_cd, assassin_guaranteed_crit
    global assassin_shadow_cd, assassin_shadow_active, assassin_shadow_sink_timer, assassin_shadow_timer, assassin_shadows, assassin_shadow_boss, class_history
    global wizard_skill_cd

    if checkpoint:
        player_hp = checkpoint["player_hp"]
        max_hp = checkpoint["max_hp"]
        base_damage = checkpoint["base_damage"]
        damage_bonus = checkpoint["damage_bonus"]
        crit_chance = checkpoint["crit_chance"]
        potions = checkpoint["potions"]
        kills = checkpoint["kills"]
        max_monsters = checkpoint["max_monsters"]
        next_population_milestone = checkpoint["next_population_milestone"]
        next_boss_kill = checkpoint["next_boss_kill"]
        stamina = checkpoint["stamina"]
        mana = checkpoint.get("mana", max_mana)
        class_hp_bonus = checkpoint.get("class_hp_bonus", 0)
        next_heal_drop = checkpoint.get("next_heal_drop", next_heal_drop)
        next_buff_drop = checkpoint.get("next_buff_drop", next_buff_drop)
        rogue_elapsed = checkpoint.get("rogue_elapsed", 0.0)
        class_history = checkpoint.get("class_history", class_history[:])
        apply_class(checkpoint["selected_class"], preserve_progress=True)
    attack_cooldown = damage_cooldown = attack_visual_timer = 0.0
    player_hitstun = player_slow_timer = 0.0
    healing_active = False
    healing_elapsed = 0.0
    dash_timer = dash_recovery = dash_invuln = 0.0
    knight_combo_step = 0
    knight_combo_timer = knight_post_combo_slow = 0.0
    knight_lunge_timer = knight_shield_cd = 0.0
    knight_lunge_direction = (1.0, 0.0)
    knight_parry_timer = knight_parry_cd = 0.0
    knight_parry_triggered = False
    vulleye_s1_cd = vulleye_s2_cd = vulleye_ult_cd = 0.0
    vulleye_s12_uses = checkpoint.get("vulleye_s12_uses", 0) if checkpoint else 0
    vulleye_ult_unlocked = checkpoint.get("vulleye_ult_unlocked", False) if checkpoint else False
    vulleye_ult_waves_left = 0
    vulleye_ult_wave_timer = 0.0
    vulleye_ammo = checkpoint.get("vulleye_ammo", vulleye_max_ammo) if checkpoint else vulleye_max_ammo
    vulleye_reloads_left = checkpoint.get("vulleye_reloads_left", 8) if checkpoint else 8
    vulleye_reload_timer = 0.0
    knight_lunge_timer = knight_shield_cd = 0.0
    assassin_invis_timer = assassin_skill_cd = wizard_skill_cd = 0.0
    assassin_guaranteed_crit = False
    assassin_shadow_cd = assassin_shadow_timer = assassin_shadow_sink_timer = 0.0
    assassin_shadow_active = False
    assassin_shadows = []
    assassin_shadow_boss = None
    boss = None
    monsters = []
    drops = []
    projectiles = []
    class_gate_open = False
    player.center = (WIDTH // 2, HEIGHT - 100)
    mode = CLASS_SELECT


def enter_class_room():
    global mode, class_gate_open
    mode = CLASS_SELECT
    class_gate_open = False
    player.center = (WIDTH // 2, HEIGHT - 95)


def leave_class_room():
    global mode, monsters, drops, projectiles, rogue_elapsed, monster_spawn_timer
    save_checkpoint()
    mode = ROGUE
    monsters = []
    drops = []
    projectiles = []
    rogue_elapsed = 0.0
    monster_spawn_timer = 0.0
    player.center = (WIDTH // 2, HEIGHT // 2)
    for _ in range(min(5, max_monsters)):
        spawn_monster()


def draw_class_room():
    screen.fill((24, 25, 42))
    draw_text("CHOOSE YOUR CLASS", WIDTH // 2 - 170, 35, WHITE, big_font)
    draw_text("Step onto a pad to select a class", WIDTH // 2 - 130, 95, (190, 195, 220))
    for pad in class_pads:
        name = pad["name"]
        data = CLASS_DATA[name]
        r = pad["rect"]
        pygame.draw.rect(screen, (48, 50, 75), r.inflate(44, 42), border_radius=10)
        pygame.draw.rect(screen, data["color"], r, border_radius=9)
        outline = WHITE if selected_class == name else (110, 115, 145)
        outline_width = 3 if selected_class == name else 1
        pygame.draw.rect(screen, outline, r, outline_width, border_radius=9)
        pygame.draw.circle(screen, WHITE, (r.centerx, r.centery - 9), 14, 3)
        pygame.draw.line(screen, WHITE, (r.centerx, r.centery + 7), (r.centerx, r.centery + 30), 5)
        draw_text(name, r.centerx - 28, r.y - 26, WHITE, small_font)
        draw_text(data["desc"], r.x - 55, r.bottom + 8, (205, 205, 220), small_font)
        plate = pygame.Rect(r.centerx - 35, r.bottom + 34, 70, 17)
        pygame.draw.rect(screen, YELLOW if player.colliderect(plate) else (100, 100, 115), plate, border_radius=4)
        if player.colliderect(plate):
            draw_text("SELECTED", plate.x - 8, plate.y + 20, YELLOW, small_font)
    pygame.draw.rect(screen, CLASS_DATA[selected_class]["color"], player, border_radius=6)
    pygame.draw.rect(screen, WHITE, player, 2, border_radius=6)
    if class_gate_open:
        gate = pygame.Rect(WIDTH // 2 - 55, HEIGHT - 85, 110, 70)
        pygame.draw.rect(screen, (105, 70, 45), gate, border_radius=8)
        pygame.draw.rect(screen, (230, 190, 115), gate, 4, border_radius=8)
        pygame.draw.rect(screen, (25, 20, 35), gate.inflate(-24, -12), border_radius=5)
        draw_text("ENTER", gate.x + 24, gate.y - 25, YELLOW, small_font)
    draw_text(f"Class: {selected_class} | WASD: Move | Arrow Keys: Class Skills", 15, HEIGHT - 30, WHITE, small_font)


def draw_upgrade_room():
    screen.fill((28, 24, 38))
    draw_text("UPGRADE CHAMBER", WIDTH // 2 - 190, 65, WHITE, big_font)
    draw_text("Weapon upgrades will be available here in a future update", WIDTH // 2 - 180, 145, (200, 190, 220))
    gate = pygame.Rect(WIDTH // 2 - 65, HEIGHT // 2 - 20, 130, 170)
    pygame.draw.rect(screen, (110, 75, 45), gate, border_radius=12)
    pygame.draw.rect(screen, (235, 195, 115), gate, 5, border_radius=12)
    pygame.draw.rect(screen, (25, 20, 35), gate.inflate(-30, -20), border_radius=8)
    pygame.draw.rect(screen, CLASS_DATA[selected_class]["color"], player, border_radius=6)
    pygame.draw.rect(screen, WHITE, player, 2, border_radius=6)
    draw_text("Enter the gate to return to Class Selection", WIDTH // 2 - 160, HEIGHT - 45, WHITE, small_font)


def reset_game():
    global mode, score, speed, portal, obstacles, spawn_timer, next_milestone
    global player_hp, max_hp, base_damage, damage_bonus, crit_chance, potions, kills
    global drops, monsters, projectiles, boss, next_heal_drop, next_buff_drop
    global attack_cooldown, damage_cooldown, attack_visual_timer
    global player_hitstun, player_slow_timer, healing_active, healing_elapsed, healing_start_hp, healing_amount
    global monster_spawn_timer, max_monsters, next_population_milestone
    global next_boss_kill, rogue_elapsed, critical_effects, floating_texts
    global velocity_y, on_ground, stamina, mana, dash_timer, dash_recovery, dash_invuln
    global selected_class, checkpoint, class_gate_open
    global space_down, space_hold_time, sprinting, class_hp_bonus, spell_clash
    global knight_combo_step, knight_combo_timer, knight_post_combo_slow, knight_parry_timer, knight_parry_cd, knight_parry_triggered
    global vulleye_s1_cd, vulleye_s2_cd, vulleye_ult_cd, vulleye_s12_uses, vulleye_ult_unlocked, vulleye_ult_waves_left, vulleye_ult_wave_timer
    global vulleye_ammo, vulleye_reloads_left, vulleye_reload_timer
    global knight_lunge_timer, knight_lunge_direction, knight_shield_cd
    global assassin_invis_timer, assassin_skill_cd, assassin_guaranteed_crit
    global assassin_shadow_cd, assassin_shadow_active, assassin_shadow_sink_timer, assassin_shadow_timer, assassin_shadows, assassin_shadow_boss, class_history
    global wizard_skill_cd

    mode = DINO
    score, speed = 0, 6
    portal = None
    obstacles = []
    spawn_timer = 0
    next_milestone = 100
    velocity_y = 0.0
    on_ground = True
    dino.bottom = GROUND_Y

    player.center = (WIDTH // 2, HEIGHT // 2)
    player_hp = max_hp = 100
    base_damage = 10
    damage_bonus = 0.0
    crit_chance = 0
    potions = kills = 0
    attack_cooldown = damage_cooldown = attack_visual_timer = 0.0
    player_hitstun = player_slow_timer = 0.0
    healing_active = False
    healing_elapsed = 0.0
    healing_start_hp = 0.0
    healing_amount = 0.0
    stamina = max_stamina
    mana = max_mana
    dash_timer = dash_recovery = dash_invuln = 0.0
    space_down = sprinting = False
    space_hold_time = 0.0
    checkpoint = None
    class_gate_open = False
    class_hp_bonus = 0

    knight_combo_step = 0
    knight_combo_timer = knight_post_combo_slow = 0.0
    knight_lunge_timer = knight_shield_cd = 0.0
    knight_lunge_direction = (1.0, 0.0)
    knight_parry_timer = knight_parry_cd = 0.0
    knight_parry_triggered = False

    vulleye_s1_cd = vulleye_s2_cd = vulleye_ult_cd = 0.0
    vulleye_s12_uses = 0
    vulleye_ult_unlocked = False
    vulleye_ult_waves_left = 0
    vulleye_ult_wave_timer = 0.0
    vulleye_ammo = vulleye_max_ammo
    vulleye_reloads_left = 8
    vulleye_reload_timer = 0.0

    assassin_invis_timer = assassin_skill_cd = wizard_skill_cd = 0.0
    assassin_guaranteed_crit = False
    assassin_shadow_cd = assassin_shadow_timer = assassin_shadow_sink_timer = 0.0
    assassin_shadow_active = False
    assassin_shadows = []
    assassin_shadow_boss = None
    class_history = []

    apply_class("Knight", preserve_progress=False)

    drops = []
    next_heal_drop = random.randint(5, 7)
    next_buff_drop = random.randint(10, 15)
    monsters = []
    projectiles = []
    monster_spawn_timer = 0.0
    max_monsters = 5
    next_population_milestone = 25

    boss = None
    spell_clash = None
    bosses_defeated.clear()
    next_boss_kill = 75
    rogue_elapsed = 0.0
    critical_effects = []
    floating_texts = []


def enter_rogue_world():
    enter_class_room()


def spawn_monster():
    if len(monsters) >= max_monsters:
        return
    side = random.randint(0, 3)
    if side == 0:
        x, y = random.randint(0, WIDTH), -30
    elif side == 1:
        x, y = WIDTH + 30, random.randint(0, HEIGHT)
    elif side == 2:
        x, y = random.randint(0, WIDTH), HEIGHT + 30
    else:
        x, y = -30, random.randint(0, HEIGHT)
    monsters.append({
        "rect": pygame.Rect(x, y, 30, 30),
        "hp": 30,
        "max_hp": 30,
        "speed": random.uniform(125.0, 175.0),
        "wander_angle": random.uniform(0, math.tau),
        "wander_timer": random.uniform(0.5, 1.5),
        "behavior": random.choice(("player", "player", "group", "wander")),
        "damage": 10,
        "poise": 100.0,
        "max_poise": 100.0,
        "poise_regen": 18.0,
        "poise_break_timer": 0.0,
        "slow_timer": 0.0,
        "disarmed_timer": 0.0,
        "disarm_angle": random.uniform(0, math.tau),
        "orbit_angle": random.uniform(0, math.tau),
        "separation": random.uniform(1.5, 2.5),
    })


def spawn_drop(x, y, drop_type):
    drops.append({"rect": pygame.Rect(int(x), int(y), 25, 25), "type": drop_type})


def check_drop_milestones(x, y):
    global next_heal_drop, next_buff_drop
    if kills >= next_heal_drop:
        potion_chance = 0.50 if rogue_elapsed < 45.0 else 0.25
        drop_type = "potion" if random.random() < potion_chance else "instant"
        spawn_drop(x, y, drop_type)
        next_heal_drop = kills + random.randint(5, 7)
    if kills >= next_buff_drop:
        spawn_drop(x + 30, y, random.choice(buff_types))
        next_buff_drop = kills + random.randint(10, 15)


def apply_buff(buff_type):
    global damage_bonus, max_hp, player_hp, crit_chance, class_hp_bonus
    if buff_type == "damage":
        damage_bonus += 0.15
        add_text("DAMAGE +15%", player.x, player.y)
    elif buff_type == "max_hp":
        max_hp += 10
        class_hp_bonus += 10
        player_hp += 10
        add_text("MAX HP +10", player.x, player.y)
    elif buff_type == "crit":
        crit_chance = min(100, crit_chance + 5)
        add_text("CRIT +5%", player.x, player.y)


def use_potion():
    global potions, healing_active, healing_elapsed, healing_start_hp, healing_amount
    if (potions > 0 and player_hp < max_hp and not healing_active
            and player_hitstun <= 0):
        potions -= 1
        healing_active = True
        healing_elapsed = 0.0
        healing_start_hp = float(player_hp)
        healing_amount = float(max_hp - player_hp)
        add_text("HEALING...", player.x, player.y - 24, BLUE)


def register_kill(x, y):
    global kills, max_monsters, next_population_milestone, next_boss_kill
    kills += 1
    check_drop_milestones(x, y)

    while kills >= next_population_milestone:
        max_monsters += 5
        next_population_milestone += 25
        add_text("MONSTER LIMIT +5", 250, 100, YELLOW)

    if kills >= next_boss_kill and mode == ROGUE:
        next_boss_kill += 75
        start_boss_stage()


def start_boss_stage():
    global mode, boss, monsters, monster_spawn_timer
    mode = BOSS
    monsters.clear()
    monster_spawn_timer = 0.0
    available = [name for name in BOSS_POOL if name not in bosses_defeated]
    if not available:
        bosses_defeated.clear()
        available = BOSS_POOL[:]
    chosen = random.choice(available)
    boss = create_special_boss(chosen)
    boss.update({"poise": 100.0, "max_poise": 100.0, "poise_regen": 12.0, "poise_break_timer": 0.0, "slow_timer": 0.0})
    add_text("SIDE BOSS: " + chosen, WIDTH // 2 - 120, 90, ORANGE)


def update_player_recovery(dt):
    global player_hitstun, healing_active, healing_elapsed, player_hp

    player_hitstun = max(0.0, player_hitstun - dt)
    if healing_active:
        healing_elapsed = min(healing_duration, healing_elapsed + dt)
        progress = min(1.0, healing_elapsed / healing_duration)
        player_hp = min(max_hp, healing_start_hp + healing_amount * progress)
        if progress >= 1.0:
            player_hp = max_hp
            healing_active = False
            add_text("HEALED!", player.x, player.y - 24, BLUE)


def damage_player(amount, force=False, attacker=None):
    global player_hp, damage_cooldown, player_hitstun, healing_active
    global knight_parry_timer, knight_parry_triggered, assassin_invis_timer, assassin_skill_cd
    if dash_invuln > 0 or assassin_shadow_active:
        return False

    if selected_class == "Knight" and knight_parry_timer > 0:
        knight_parry_triggered = True
        knight_parry_timer = 0.0
        reflected = amount * 0.75
        add_text(f"PARRY! REFLECT {int(reflected)}", player.x - 25, player.y - 26, (165, 230, 255))
        if attacker is boss and boss is not None and not _is_boss_invulnerable():
            boss_damage(reflected, poise_amount=65.0)
        elif isinstance(attacker, dict) and attacker in monsters:
            attacker["hp"] -= reflected
            apply_poise(attacker, 55.0)
            if attacker["hp"] <= 0:
                monsters.remove(attacker)
                register_kill(attacker["rect"].x, attacker["rect"].y)
        return False

    if force or damage_cooldown <= 0:
        if healing_active:
            healing_active = False
            add_text("HEAL INTERRUPTED", player.x - 25, player.y - 30, RED)
        if assassin_invis_timer > 0:
            assassin_invis_timer = 0.0
            assassin_skill_cd = max(assassin_skill_cd, 15.0)
        player_hp -= amount
        damage_cooldown = 0.52 if force else 0.70
        player_hitstun = max(player_hitstun, 0.34)
        add_text("-" + str(int(amount)), player.x, player.y - 20, RED)
        return True
    return False


def apply_poise(target, amount):
    """Build Poise damage; breaking the bar briefly staggers the target."""
    if target is None or amount <= 0 or "poise" not in target:
        return
    if target.get("poise_break_timer", 0.0) > 0:
        return
    target["poise"] = max(0.0, target.get("poise", 0.0) - amount)
    if target["poise"] <= 0:
        target["poise_break_timer"] = 1.35
        if target is not boss:
            target["stun_timer"] = max(target.get("stun_timer", 0.0), 1.35)
        add_text("POISE BROKEN!", target["rect"].x - 8, target["rect"].y - 30, (255, 205, 105))


def player_poise_power(combo_mult=1.0):
    if selected_class == "Knight":
        return 42.0 * combo_mult
    if selected_class == "Vulleye":
        return 7.0
    if selected_class == "Assassin":
        return 18.0 if assassin_guaranteed_crit else 9.0
    if selected_class == "Wizard":
        return 4.0 if boss is not None and boss.get("name") == "LORD DOLDEMORT" else 8.0
    return 8.0


def boss_damage(amount, poise_amount=None):
    if boss is None or _is_boss_invulnerable():
        return
    boss["hp"] -= amount
    if poise_amount is None:
        poise_amount = player_poise_power()
    apply_poise(boss, poise_amount)
    add_text("-" + str(int(amount)), boss["rect"].x, boss["rect"].y - 25, YELLOW)


def trigger_critical(x, y):
    critical_effects.append({"x": int(x), "y": int(y), "life": 0.32})


def update_critical_effects(dt):
    for effect in critical_effects[:]:
        effect["life"] -= dt
        if effect["life"] <= 0:
            critical_effects.remove(effect)


def draw_critical_effects():
    for effect in critical_effects:
        progress = 1.0 - max(0.0, effect["life"]) / 0.32
        radius = int(10 + 28 * progress)
        pygame.draw.circle(screen, YELLOW, (effect["x"], effect["y"]), radius, 2)
        pygame.draw.circle(screen, WHITE, (effect["x"], effect["y"]), max(2, radius // 3), 1)


def attack():
    global attack_visual_timer, mana, vulleye_ammo, assassin_skill_cd
    global knight_combo_step, knight_combo_timer, knight_post_combo_slow
    global knight_lunge_timer, knight_lunge_direction
    global assassin_invis_timer, assassin_guaranteed_crit

    if player_hitstun > 0 or healing_active or dash_recovery > 0 or dash_timer > 0:
        return False

    hidden_strike = False
    if assassin_invis_timer > 0:
        hidden_strike = True
        assassin_invis_timer = 0.0
        assassin_skill_cd = max(assassin_skill_cd, 15.0)
        assassin_guaranteed_crit = True

    if selected_class == "Vulleye":
        if vulleye_ammo <= 0 or vulleye_reload_timer > 0:
            add_text("OUT OF KNIVES - PRESS R", player.x - 48, player.y - 24, ORANGE)
            return False
        vulleye_ammo -= 1
        attack_visual_timer = 0.14
        target = _nearest_enemy_rect(player.centerx, player.centery)
        if target is not None:
            dx = target.centerx - player.centerx
            dy = target.centery - player.centery
            dist = max(1.0, math.hypot(dx, dy))
            vx, vy = dx / dist, dy / dist
        else:
            vx, vy = math.cos(last_move_angle), math.sin(last_move_angle)
        projectiles.append({
            "kind": "vulleye_normal",
            "x": float(player.centerx),
            "y": float(player.centery),
            "vx": vx,
            "vy": vy,
            "speed": 640.0,
            "damage": base_damage * (1.0 + damage_bonus),
            "radius": 8,
            "life": 0.90,
            "hit_ids": set(),
            "color": (220, 232, 245),
            "shape": "knife",
            "angle": math.atan2(vy, vx),
            "spin": 0.0,
        })
        return True

    combo_mult = 1.0
    if selected_class == "Knight":
        if knight_combo_step == 0 or knight_combo_timer <= 0:
            knight_combo_step = 1
            knight_combo_timer = 1.3
            combo_mult = 1.0
        elif knight_combo_step == 1:
            knight_combo_step = 2
            knight_combo_timer = 1.3
            combo_mult = 1.2
            add_text("COMBO x1.2", player.x - 15, player.y - 24, (185, 215, 255))
        elif knight_combo_step == 2:
            knight_combo_step = 0
            knight_combo_timer = 0.0
            knight_lunge_timer = 0.14
            knight_lunge_direction = (math.cos(last_move_angle), math.sin(last_move_angle))
            combo_mult = 1.4
            add_text("FINISHER x1.4", player.x - 20, player.y - 24, YELLOW)

    attack_visual_timer = 0.16
    damage = base_damage * combo_mult * (1.0 + damage_bonus)
    effective_attack_range = attack_range + (18 if selected_class == "Knight" and combo_mult >= 1.4 else 0)
    boss_was_active = mode == BOSS and boss is not None

    for monster in monsters[:]:
        if distance(player, monster["rect"]) <= effective_attack_range:
            critical = assassin_guaranteed_crit or (random.random() < crit_chance / 100.0)
            final_damage = damage
            if critical:
                assassin_guaranteed_crit = False
                final_damage *= 1.5
                trigger_critical(monster["rect"].centerx, monster["rect"].centery)
                add_text("CRITICAL!", monster["rect"].x, monster["rect"].y - 25, YELLOW)
            monster["hp"] -= final_damage
            poise_hit = 18.0 if (selected_class == "Assassin" and hidden_strike) else player_poise_power(combo_mult)
            if selected_class == "Knight" and combo_mult >= 1.4:
                poise_hit += 18.0
            apply_poise(monster, poise_hit)
            add_text(int(final_damage), monster["rect"].x, monster["rect"].y, YELLOW if critical else WHITE)
            if monster["hp"] <= 0:
                monsters.remove(monster)
                register_kill(monster["rect"].x, monster["rect"].y)
                if mode == BOSS:
                    return True

    if boss_was_active and mode == BOSS and boss is not None:
        if distance(player, boss["rect"]) <= effective_attack_range:
            critical = assassin_guaranteed_crit or (random.random() < crit_chance / 100.0)
            final_damage = damage
            if critical:
                assassin_guaranteed_crit = False
                final_damage *= 1.5
                trigger_critical(boss["rect"].centerx, boss["rect"].centery)
                add_text("CRITICAL!", boss["rect"].x, boss["rect"].y - 25, YELLOW)
            boss_damage(int(final_damage), poise_amount=(18.0 if (selected_class == "Assassin" and hidden_strike) else player_poise_power(combo_mult)))
    return True


def start_vulleye_reload():
    global vulleye_reload_timer, vulleye_reloads_left
    if selected_class != "Vulleye" or vulleye_reload_timer > 0:
        return
    if vulleye_ammo >= vulleye_max_ammo:
        add_text("KNIVES FULL", player.x - 15, player.y - 24, GREEN)
        return
    vulleye_reload_timer = 0.85
    add_text("RELOADING...", player.x - 25, player.y - 24, (190, 220, 255))


def collect_drops():
    global player_hp, potions
    for drop in drops[:]:
        if player.colliderect(drop["rect"]):
            item = drop["type"]
            if item == "instant":
                player_hp = max_hp
                add_text("FULL HEAL!", player.x, player.y, WHITE)
            elif item == "potion":
                potions += 1
                add_text("+1 POTION", player.x, player.y, BLUE)
            else:
                apply_buff(item)
            drops.remove(drop)


def update_boss(dt):
    global boss, mode, spell_clash
    global damage_bonus, crit_chance
    if boss is None:
        return
    boss["poise_break_timer"] = max(0.0, boss.get("poise_break_timer", 0.0) - dt)
    boss["slow_timer"] = max(0.0, boss.get("slow_timer", 0.0) - dt)
    if boss.get("poise_break_timer", 0.0) > 0:
        defeated = boss["hp"] <= 0
    else:
        original_speed = boss.get("speed", 0.0)
        if boss.get("slow_timer", 0.0) > 0:
            boss["speed"] = original_speed * 0.48
        if boss.get("name") == "THE EGO":
            defeated = update_ego(boss, player, dt, screen.get_rect(), damage_player, add_text)
        else:
            update_special_boss(dt)
            defeated = boss["hp"] <= 0
        if boss is not None:
            boss["speed"] = original_speed
    if defeated or (boss is not None and boss["hp"] <= 0):
        defeated_name = boss["name"]
        bosses_defeated.add(defeated_name)
        add_text(defeated_name + " DEFEATED!", WIDTH // 2 - 120, HEIGHT // 2, YELLOW)
        if defeated_name == "LORD DOLDEMORT":
            damage_bonus += 0.20
            add_text("REWARD: ARCANE POWER +20%", WIDTH // 2 - 120, HEIGHT // 2 + 35, GREEN)
        elif defeated_name == "WEMMBU":
            damage_bonus += 0.15
            add_text("REWARD: MACE MIGHT +15%", WIDTH // 2 - 115, HEIGHT // 2 + 35, ORANGE)
        elif defeated_name == "THE EGO":
            crit_chance = min(100, crit_chance + 5)
            add_text("REWARD: CRIT +5%", WIDTH // 2 - 100, HEIGHT // 2 + 35, YELLOW)
        boss = None
        spell_clash = None
        monsters.clear()
        drops.clear()
        projectiles.clear()
        mode = UPGRADE
        player.center = (WIDTH // 2, HEIGHT - 90)


def draw_boss():
    if boss is not None:
        if boss.get("name") == "THE EGO":
            draw_ego(screen, boss, draw_text)
        else:
            draw_special_boss()


def _finish_assassin_shadow_skill():
    global assassin_shadow_active, assassin_shadow_cd, assassin_shadow_timer
    global assassin_shadow_sink_timer, assassin_shadows, assassin_shadow_boss
    assassin_shadow_active = False
    assassin_shadow_timer = 0.0
    assassin_shadow_sink_timer = 0.0
    assassin_shadows = []
    assassin_shadow_boss = None
    assassin_shadow_cd = 20.0
    add_text("RETURN TO BODY", player.x - 30, player.y - 28, (185, 155, 225))


def update_assassin_shadows(dt):
    global assassin_shadow_active, assassin_shadow_timer, assassin_shadow_sink_timer, assassin_shadows, assassin_shadow_boss
    if not assassin_shadow_active:
        return
    assassin_shadow_timer = max(0.0, assassin_shadow_timer - dt)

    # Finish the sink animation first, then actually move all three shadows together.
    if assassin_shadow_sink_timer > 0:
        assassin_shadow_sink_timer = max(0.0, assassin_shadow_sink_timer - dt)
        if assassin_shadow_sink_timer <= 0 and not assassin_shadows:
            classes = list(class_history[-3:])
            while len(classes) < 3:
                classes.insert(0, "Assassin")
            offsets = [(-28, -18), (28, -18), (0, 28)]
            for idx, class_name in enumerate(classes[-3:]):
                ox, oy = offsets[idx]
                assassin_shadows.append({
                    "class": class_name, "x": float(player.centerx + ox), "y": float(player.centery + oy),
                    "hits": 0, "kills": 0, "attack_cd": 0.25 * idx, "touch_cd": 0.0,
                    "anim": random.random() * math.tau,
                })
            add_text("3 SHADOWS SUMMONED", player.x - 40, player.y - 30, (165, 130, 210))
        return

    # At a boss encounter, the three shadows converge beside the boss before merging.
    if boss is not None and assassin_shadow_boss is None and assassin_shadows:
        merge_x = max(42, min(WIDTH - 42, boss["rect"].centerx - 92))
        merge_y = max(48, min(HEIGHT - 48, boss["rect"].centery))
        all_arrived = True
        for sh in assassin_shadows:
            sh["anim"] += dt * 5.0
            dx, dy = merge_x - sh["x"], merge_y - sh["y"]
            dist = max(1.0, math.hypot(dx, dy))
            if dist > 17.0:
                all_arrived = False
                step = min(dist, 260.0 * dt)
                sh["x"] += dx / dist * step
                sh["y"] += dy / dist * step
        if all_arrived:
            assassin_shadows.clear()
            assassin_shadow_boss = {
                "name": boss.get("name", "BOSS"),
                "x": float(merge_x), "y": float(merge_y),
                "attack_cd": 0.0, "anim": 0.0,
            }
            add_text("SHADOWS MERGED!", int(merge_x) - 48, int(merge_y) - 48, (185, 145, 235))

    if assassin_shadow_boss is not None:
        shb = assassin_shadow_boss
        shb["anim"] += dt * 3.0
        shb["attack_cd"] = max(0.0, shb["attack_cd"] - dt)
        if boss is not None:
            tx, ty = boss["rect"].center
            dx, dy = tx - shb["x"], ty - shb["y"]
            dist = max(1.0, math.hypot(dx, dy))
            # Only 25% of normal shadow effectiveness (75% weaker).
            step = min(dist, 62.5 * dt)
            shb["x"] += dx / dist * step
            shb["y"] += dy / dist * step
            if dist <= 92 and shb["attack_cd"] <= 0 and not _is_boss_invulnerable():
                boss_damage(max(1, int(base_damage * (1.0 + damage_bonus) * 0.25)), poise_amount=1.0)
                shb["attack_cd"] = 1.8
                add_text("SHADOW BOSS", boss["rect"].x, boss["rect"].y - 22, (185, 145, 235))
        if assassin_shadow_timer <= 0 or boss is None:
            _finish_assassin_shadow_skill()
        return

    if assassin_shadow_timer <= 0 or (not assassin_shadows and assassin_shadow_sink_timer <= 0):
        _finish_assassin_shadow_skill()
        return
    for sh in assassin_shadows[:]:
        sh["anim"] += dt * 5.0
        sh["attack_cd"] = max(0.0, sh["attack_cd"] - dt)
        sh["touch_cd"] = max(0.0, sh["touch_cd"] - dt)
        if sh["hits"] >= 3 or sh["kills"] >= 3:
            assassin_shadows.remove(sh)
            continue
        target = min(monsters, key=lambda m: math.hypot(m["rect"].centerx - sh["x"], m["rect"].centery - sh["y"])) if monsters else None
        if target is not None:
            tx, ty = target["rect"].center
            dx, dy = tx - sh["x"], ty - sh["y"]
            dist = max(1.0, math.hypot(dx, dy))
            cls = sh["class"]
            move_speed = {"Knight": 185.0, "Vulleye": 225.0, "Assassin": 260.0, "Wizard": 195.0}.get(cls, 190.0)
            reach = 155.0 if cls in ("Vulleye", "Wizard") else 48.0
            if dist > reach * 0.72:
                step = min(dist, move_speed * dt)
                sh["x"] += dx / dist * step
                sh["y"] += dy / dist * step
            elif sh["attack_cd"] <= 0:
                dmg = (base_damage * (1.0 + damage_bonus) * 0.5)
                target["hp"] -= dmg
                poise = 18.0 if cls == "Knight" else 4.0
                apply_poise(target, poise)
                add_text(f"SHADOW -{int(dmg)}", target["rect"].x, target["rect"].y - 18, (175, 150, 220))
                sh["attack_cd"] = 0.72 if cls != "Assassin" else 0.52
                if target["hp"] <= 0 and target in monsters:
                    monsters.remove(target)
                    register_kill(target["rect"].x, target["rect"].y)
                    sh["kills"] += 1
        # Monsters can hit each shadow three times before it fades.
        if sh["touch_cd"] <= 0:
            for m in monsters:
                if math.hypot(m["rect"].centerx - sh["x"], m["rect"].centery - sh["y"]) <= 31:
                    sh["hits"] += 1
                    sh["touch_cd"] = 0.65
                    add_text(f"SHADOW HIT {sh['hits']}/3", int(sh["x"]), int(sh["y"] - 24), (205, 170, 235))
                    break

    if assassin_shadow_timer <= 0 or not assassin_shadows:
        _finish_assassin_shadow_skill()


def update_monsters(dt):
    for monster in monsters[:]:
        rect = monster["rect"]
        monster["slow_timer"] = max(0.0, monster.get("slow_timer", 0.0) - dt)
        monster["poise_break_timer"] = max(0.0, monster.get("poise_break_timer", 0.0) - dt)
        if monster.get("disarmed_timer", 0.0) > 0:
            monster["disarmed_timer"] = max(0.0, monster["disarmed_timer"] - dt)
            piece = monster.get("disarm_piece", rect.center)
            dx_piece, dy_piece = piece[0] - rect.centerx, piece[1] - rect.centery
            piece_dist = max(1.0, math.hypot(dx_piece, dy_piece))
            if piece_dist > 24.0 and monster["disarmed_timer"] > 0:
                step = min(piece_dist, 72.0 * dt)
                rect.x += round(dx_piece / piece_dist * step)
                rect.y += round(dy_piece / piece_dist * step)
                rect.clamp_ip(screen.get_rect())
            else:
                monster["disarmed_timer"] = 0.0
                monster.pop("disarm_piece", None)
            continue
        if monster.get("stun_timer", 0) > 0:
            monster["stun_timer"] = max(0.0, monster["stun_timer"] - dt)
            continue
        monster["wander_timer"] -= dt
        if monster["wander_timer"] <= 0:
            monster["wander_timer"] = random.uniform(0.55, 1.35)
            monster["wander_angle"] += random.uniform(-1.25, 1.25)
            monster["behavior"] = random.choice(("player", "player", "group", "wander"))

        effective_behavior = "wander" if assassin_invis_timer > 0 else monster["behavior"]

        if effective_behavior == "player":
            orbit = monster["wander_angle"]
            target_x = player.centerx + math.cos(orbit) * random.uniform(55, 105)
            target_y = player.centery + math.sin(orbit) * random.uniform(55, 105)
        elif effective_behavior == "group":
            others = [m for m in monsters if m is not monster]
            if others:
                target = min(others, key=lambda m: distance(rect, m["rect"]))["rect"]
                target_x, target_y = target.center
            else:
                target_x = rect.centerx + math.cos(monster["wander_angle"]) * 100
                target_y = rect.centery + math.sin(monster["wander_angle"]) * 100
        else:
            target_x = rect.centerx + math.cos(monster["wander_angle"]) * 100
            target_y = rect.centery + math.sin(monster["wander_angle"]) * 100

        move_x = target_x - rect.centerx
        move_y = target_y - rect.centery
        sep_x = sep_y = 0.0
        for other in monsters:
            if other is monster:
                continue
            other_rect = other["rect"]
            dx, dy = rect.centerx - other_rect.centerx, rect.centery - other_rect.centery
            d = math.hypot(dx, dy)
            if 0 < d < 48:
                strength = (48 - d) / 48
                sep_x += dx / d * strength
                sep_y += dy / d * strength
        move_x += sep_x * 75
        move_y += sep_y * 75
        length = math.hypot(move_x, move_y)
        if length:
            move_x, move_y = move_x / length, move_y / length
            slow_mult = 0.48 if monster.get("slow_timer", 0.0) > 0 else 1.0
            rect.x += round(move_x * monster["speed"] * slow_mult * dt)
            rect.y += round(move_y * monster["speed"] * slow_mult * dt)
        rect.clamp_ip(screen.get_rect())
        if distance(player, rect) < 38 and assassin_invis_timer <= 0:
            damage_player(monster["damage"], attacker=monster)


def draw_drop(drop):
    rect = drop["rect"]
    item = drop["type"]
    if item == "instant":
        pygame.draw.circle(screen, WHITE, rect.center, 14)
        pygame.draw.circle(screen, YELLOW, rect.center, 6)
    elif item == "potion":
        pygame.draw.rect(screen, BLUE, rect, border_radius=5)
        pygame.draw.rect(screen, WHITE, (rect.x + 7, rect.y - 5, 11, 7))
    elif item == "damage":
        pygame.draw.rect(screen, RED, rect)
        draw_text("D", rect.x + 6, rect.y + 1, WHITE, small_font)
    elif item == "max_hp":
        pygame.draw.circle(screen, (240, 70, 100), rect.center, 13)
        draw_text("+", rect.x + 7, rect.y + 1, WHITE, small_font)
    elif item == "crit":
        pygame.draw.circle(screen, YELLOW, rect.center, 13)
        draw_text("C", rect.x + 7, rect.y + 1, BLACK, small_font)


def _get_class_skill_rows():
    """Return structured skill rows: (label, key_hint, state_text, color)."""
    if selected_class == "Knight":
        if knight_parry_timer > 0:
            s1_state, s1_col = f"ACTIVE {knight_parry_timer:.1f}s", (130, 230, 255)
        elif knight_parry_cd > 0:
            s1_state, s1_col = f"Cooldown {knight_parry_cd:.1f}s", ORANGE
        else:
            s1_state, s1_col = "Ready", GREEN
        return [
            ("Skill 1: Parry", "[UP]", s1_state, s1_col),
            ("Skill 2: Shield Bash", "[DOWN]", f"Cooldown {knight_shield_cd:.1f}s" if knight_shield_cd > 0 else "Ready", ORANGE if knight_shield_cd > 0 else GREEN),
            ("Ultimate: -", "[-]", "Locked", (145, 150, 165)),
        ]
    if selected_class == "Vulleye":
        s1_state = f"Cooldown {vulleye_s1_cd:.1f}s" if vulleye_s1_cd > 0 else "Ready"
        s1_col = ORANGE if vulleye_s1_cd > 0 else GREEN
        s2_state = f"Cooldown {vulleye_s2_cd:.1f}s" if vulleye_s2_cd > 0 else "Ready"
        s2_col = ORANGE if vulleye_s2_cd > 0 else GREEN
        if not vulleye_ult_unlocked:
            ult_state = f"Locked ({vulleye_s12_uses}/12 uses)"
            ult_col = (165, 170, 190)
        elif vulleye_ult_cd > 0:
            ult_state = f"Cooldown {vulleye_ult_cd:.1f}s"
            ult_col = ORANGE
        else:
            ult_state = "Ready"
            ult_col = YELLOW
        return [
            ("Skill 1: Ricochet Sniper (1-3 hits)", "[UP]", s1_state, s1_col),
            ("Skill 2: Slow Knife (5s)", "[DOWN]", s2_state, s2_col),
            ("Ultimate: Blade Storm", "[RIGHT]", ult_state, ult_col),
        ]
    if selected_class == "Assassin":
        if assassin_invis_timer > 0:
            s_state, s_col = f"ACTIVE {assassin_invis_timer:.1f}s", (215, 145, 245)
        elif assassin_skill_cd > 0:
            s_state, s_col = f"Cooldown {assassin_skill_cd:.1f}s", ORANGE
        else:
            s_state, s_col = "Ready", GREEN
        shadow_state = "ACTIVE" if assassin_shadow_active else (f"Cooldown {assassin_shadow_cd:.1f}s" if assassin_shadow_cd > 0 else "Ready")
        shadow_col = (190, 155, 225) if assassin_shadow_active else (ORANGE if assassin_shadow_cd > 0 else GREEN)
        return [
            ("Skill 1: Invisibility", "[RIGHT]", s_state, s_col),
            ("Skill 2: Shadow Split", "[DOWN]", shadow_state, shadow_col),
        ]
    # Wizard
    if (
        boss is not None
        and boss.get("name") == "LORD DOLDEMORT"
        and boss.get("state") in ("avada_charge", "avada_beam")
    ):
        w_state, w_col = "COUNTER READY!", GREEN
    elif wizard_skill_cd > 0:
        w_state, w_col = f"Cooldown {wizard_skill_cd:.1f}s", ORANGE
    else:
        w_state, w_col = "Ready", GREEN
    return [
        ("Skill 1: Expelliarmus / Clash", "[RIGHT]", w_state, w_col),
    ]


def draw_rogue_world():
    screen.fill((30, 30, 45))
    for x in range(0, WIDTH, 50):
        pygame.draw.line(screen, (45, 45, 65), (x, 0), (x, HEIGHT))
    for y in range(0, HEIGHT, 50):
        pygame.draw.line(screen, (45, 45, 65), (0, y), (WIDTH, y))

    for drop in drops:
        draw_drop(drop)

    for proj in projectiles:
        px, py = float(proj["x"]), float(proj["y"])
        ang = proj.get("angle", 0.0) + proj.get("spin", 0.0)
        cos_a, sin_a = math.cos(ang), math.sin(ang)
        perp_x, perp_y = -sin_a, cos_a
        scale = 1.35 if proj["kind"] in ("vulleye_sniper", "vulleye_ult") else 1.15
        tip = (int(px + cos_a * 14 * scale), int(py + sin_a * 14 * scale))
        hilt = (int(px - cos_a * 5 * scale), int(py - sin_a * 5 * scale))
        pommel = (int(px - cos_a * 12 * scale), int(py - sin_a * 12 * scale))
        edge_l = (int(px + cos_a * 1 * scale + perp_x * 4.5 * scale), int(py + sin_a * 1 * scale + perp_y * 4.5 * scale))
        edge_r = (int(px + cos_a * 1 * scale - perp_x * 4.5 * scale), int(py + sin_a * 1 * scale - perp_y * 4.5 * scale))
        guard_l = (int(hilt[0] + perp_x * 6 * scale), int(hilt[1] + perp_y * 6 * scale))
        guard_r = (int(hilt[0] - perp_x * 6 * scale), int(hilt[1] - perp_y * 6 * scale))
        trail_end = (int(px - cos_a * 24 * scale), int(py - sin_a * 24 * scale))

        # Motion trail & metallic throwing knife silhouette
        pygame.draw.line(screen, proj["color"], (int(px), int(py)), trail_end, 2)
        pygame.draw.polygon(screen, proj["color"], [tip, edge_l, hilt, edge_r])
        pygame.draw.line(screen, WHITE, tip, hilt, 1)
        pygame.draw.line(screen, (235, 195, 85), guard_l, guard_r, 3)
        pygame.draw.line(screen, (85, 58, 42), hilt, pommel, 3)

    for monster in monsters:
        rect = monster["rect"]
        if monster.get("disarmed_timer", 0.0) > 0:
            progress = 1.0 - monster["disarmed_timer"] / 2.6
            piece = monster.get("disarm_piece", (rect.centerx + 35, rect.centery))
            pygame.draw.rect(screen, (115, 75, 105), rect, border_radius=5)
            wx, wy = int(piece[0]), int(piece[1])
            ang = monster.get("disarm_weapon_angle", 0.0)
            tip = (wx + int(math.cos(ang) * 17), wy + int(math.sin(ang) * 17))
            hilt = (wx - int(math.cos(ang) * 10), wy - int(math.sin(ang) * 10))
            pygame.draw.line(screen, (255, 220, 130), hilt, tip, 4)
            pygame.draw.line(screen, WHITE, (wx, wy), tip, 2)
            pygame.draw.circle(screen, (255, 190, 90), (wx, wy), 5, 2)
            pygame.draw.circle(screen, (150, 205, 255), (rect.centerx, rect.y - 13), 4, 1)
        else:
            pygame.draw.rect(screen, RED, rect, border_radius=4)
        if monster.get("stun_timer", 0) > 0:
            pygame.draw.circle(screen, (110, 205, 255), (rect.centerx, rect.y - 14), 5, 2)
        pygame.draw.rect(screen, BLACK, (rect.x, rect.y - 8, rect.width, 4))
        pygame.draw.rect(screen, GREEN, (rect.x, rect.y - 8, max(0, int(rect.width * monster["hp"] / monster["max_hp"])), 4))
        pygame.draw.rect(screen, (55, 55, 65), (rect.x, rect.y - 3, rect.width, 3))
        poise_ratio = max(0.0, min(1.0, monster.get("poise", 0.0) / max(1.0, monster.get("max_poise", 100.0))))
        pygame.draw.rect(screen, (215, 180, 105), (rect.x, rect.y - 3, int(rect.width * poise_ratio), 3))

    if mode == BOSS:
        draw_boss()
        if boss is not None and boss.get("max_poise", 0) > 0:
            bx = (WIDTH - 300) // 2
            pygame.draw.rect(screen, (35, 30, 25), (bx, 84, 300, 6))
            pr = max(0.0, min(1.0, boss.get("poise", 0.0) / boss["max_poise"]))
            pygame.draw.rect(screen, (220, 175, 95), (bx, 84, int(300 * pr), 6))

    # Merged Assassin shadows imitate the current boss at one-quarter strength.
    if assassin_shadow_boss is not None:
        shb = assassin_shadow_boss
        sx, sy = int(shb["x"]), int(shb["y"])
        pulse = int(4 * math.sin(shb["anim"]))
        shadow_rect = pygame.Rect(sx - 36, sy - 42 + pulse, 72, 84)
        pygame.draw.ellipse(screen, (10, 8, 18), shadow_rect)
        # Reuse the encountered boss's own drawing routine on a larger shadow copy.
        if boss is not None and boss.get("name") == shb["name"]:
            shadow_form = dict(boss)
            shadow_form["rect"] = pygame.Rect(0, 0, 68, 78)
            shadow_form["rect"].center = (sx, sy + pulse)
            shadow_form["state"] = "chase"
            if shb["name"] == "THE EGO":
                shadow_form["trail"] = []
                draw_ego(screen, shadow_form, draw_text)
            elif shb["name"] == "WEMMBU":
                shadow_form["white_orbs"] = []
                shadow_form["white_bursts"] = []
                shadow_form["tnt_bombs"] = []
                shadow_form["tnt_explosions"] = []
                shadow_form["phase_flash"] = 0.0
                _draw_wemmbu(shadow_form)
            elif shb["name"] == "LORD DOLDEMORT":
                shadow_form["nprma_bolts"] = []
                shadow_form["teleport_target"] = None
                _draw_lord_doldemort(shadow_form)
        pygame.draw.ellipse(screen, (190, 150, 235), shadow_rect, 3)
        draw_text(f"SHADOW {shb['name']} 25%", sx - 66, sy - 57 + pulse, (210, 185, 245), small_font)

    # Shadow doubles retain the class color as a subtle rim around a dark silhouette.
    for sh in assassin_shadows:
        shadow_col = CLASS_DATA.get(sh["class"], CLASS_DATA["Assassin"])["color"]
        sx, sy = int(sh["x"]), int(sh["y"])
        pulse = int(2 * math.sin(sh["anim"]))
        shadow_rect = pygame.Rect(sx - 13, sy - 15 + pulse, 26, 30)
        pygame.draw.ellipse(screen, (12, 10, 20), shadow_rect)
        pygame.draw.ellipse(screen, shadow_col, shadow_rect, 2)
        pygame.draw.circle(screen, (190, 175, 220), (sx, sy - 3 + pulse), 4)
        draw_text(f"{sh['hits']}/3 | {sh['kills']}/3", sx - 25, sy - 29, (205, 180, 230), small_font)

    base_col = CLASS_DATA[selected_class]["color"]
    player_color = WHITE if damage_cooldown > 0 else base_col
    player_visual = player.copy()
    if player_hitstun > 0:
        hurt_phase = 0.34 - player_hitstun
        player_visual.x += int(math.sin(hurt_phase * 48.0) * 4)
        player_color = (255, 105, 105)
    elif healing_active:
        player_color = (105, 185, 255)
    elif dash_timer > 0 or dash_invuln > 0:
        player_color = (115, 235, 245)

    if assassin_shadow_active:
        sink_progress = 1.0 - (assassin_shadow_sink_timer / 0.55) if assassin_shadow_sink_timer > 0 else 1.0
        shadow_y = player_visual.y + int(18 * sink_progress)
        pygame.draw.ellipse(screen, (8, 7, 14), (player_visual.x - 5, shadow_y + 20, player_visual.width + 10, 13))
        if assassin_shadow_sink_timer > 0:
            pygame.draw.rect(screen, (25, 22, 35), player_visual, 2, border_radius=5)
    elif assassin_invis_timer > 0:
        ghost = pygame.Surface((player_visual.width, player_visual.height), pygame.SRCALPHA)
        pygame.draw.rect(ghost, (*base_col, 95), ghost.get_rect(), border_radius=5)
        pygame.draw.rect(ghost, (235, 190, 255, 150), ghost.get_rect(), 2, border_radius=5)
        screen.blit(ghost, player_visual.topleft)
    else:
        pygame.draw.rect(screen, player_color, player_visual, border_radius=5)
        pygame.draw.rect(screen, WHITE, player_visual, 2, border_radius=5)

    if knight_parry_timer > 0:
        pygame.draw.circle(screen, (140, 225, 255), player.center, 28, 2)
    if player_hitstun > 0:
        pygame.draw.circle(screen, (255, 115, 115), player.center, 27, 2)
    elif healing_active:
        pulse = int(3 * (0.5 + 0.5 * math.sin(healing_elapsed * 12.0)))
        pygame.draw.circle(screen, (95, 180, 255), player.center, 27 + pulse, 2)
    elif dash_timer > 0 or dash_invuln > 0:
        pygame.draw.ellipse(screen, (100, 235, 245), player.inflate(18, 10), 2)

    if attack_visual_timer > 0 and selected_class != "Vulleye":
        pygame.draw.circle(screen, YELLOW, player.center, attack_range, 3)

    # Top-left HUD
    draw_text(f"HP: {max(0, int(player_hp))}/{max_hp}", 15, 12, WHITE)
    pygame.draw.rect(screen, RED, (15, 36, 200, 13))
    hp_ratio = max(0.0, min(1.0, player_hp / max_hp)) if max_hp else 0.0
    pygame.draw.rect(screen, GREEN, (15, 36, int(200 * hp_ratio), 13))
    pygame.draw.rect(screen, WHITE, (15, 36, 200, 13), 1)

    # Stamina bar (Mana has been removed from class combat.)
    pygame.draw.rect(screen, BLACK, (15, 55, 200, 10))
    pygame.draw.rect(screen, (80, 205, 225), (15, 55, int(200 * (stamina / max_stamina)), 10))
    pygame.draw.rect(screen, WHITE, (15, 55, 200, 10), 1)
    draw_text(f"Stamina: {int(stamina)}/{int(max_stamina)}", 222, 52, (125, 220, 240), small_font)

    draw_text(f"Class: {selected_class}", 15, 73, CLASS_DATA[selected_class]["color"])
    draw_text(f"Kills: {kills}  |  Potions [E]: {potions}", 15, 95, YELLOW, small_font)
    draw_text(
        f"Damage: {base_damage * (1 + damage_bonus):.1f}  |  Crit: {crit_chance}%  |  Monsters: {len(monsters)}/{max_monsters}",
        15, 113, WHITE, small_font,
    )
    if selected_class == "Vulleye":
        draw_text(f"KNIVES: {vulleye_ammo}/{vulleye_max_ammo}  |  RELOADS [R]: UNLIMITED", 15, 132, (180, 235, 190), small_font)
        if vulleye_reload_timer > 0:
            draw_text("RELOADING...", 15, 148, ORANGE, small_font)
        for knife_i in range(vulleye_max_ammo):
            kx = 150 + knife_i * 15
            ky = 150
            knife_col = (190, 235, 205) if knife_i < vulleye_ammo else (75, 80, 90)
            pygame.draw.polygon(screen, knife_col, [(kx + 7, ky - 6), (kx + 10, ky + 4), (kx + 7, ky + 2), (kx + 4, ky + 4)])
            pygame.draw.line(screen, (215, 190, 120), (kx + 7, ky + 2), (kx + 7, ky + 8), 2)

    # Separated Skill UI panel
    skill_rows = _get_class_skill_rows()
    panel_h = 24 + len(skill_rows) * 20
    panel = pygame.Rect(15, 174 if selected_class == "Vulleye" else 138, 360, panel_h)
    pygame.draw.rect(screen, (20, 22, 34), panel, border_radius=6)
    pygame.draw.rect(screen, (95, 105, 135), panel, 1, border_radius=6)
    draw_text("SKILLS", panel.x + 8, panel.y + 4, (190, 200, 225), small_font)
    for idx, (s_name, key_hint, status_txt, st_col) in enumerate(skill_rows):
        ry = panel.y + 22 + idx * 20
        draw_text(f"{key_hint} {s_name}", panel.x + 8, ry, WHITE, small_font)
        draw_text(status_txt, panel.x + 210, ry, st_col, small_font)

    controls_text = (
        "WASD: Move | SPACE: Sprint/Dash | LEFT: Attack | "
        "UP/DOWN/RIGHT: Class Skills | E: Heal | Vulleye: R Reload"
    )
    draw_text(controls_text, 15, HEIGHT - 28, WHITE, small_font)

    if healing_active:
        heal_progress = min(1.0, healing_elapsed / healing_duration)
        heal_x, heal_y, heal_w, heal_h = WIDTH - 220, 18, 190, 13
        draw_text("HEALING", heal_x, heal_y + 17, (120, 195, 255), small_font)
        pygame.draw.rect(screen, BLACK, (heal_x, heal_y, heal_w, heal_h))
        pygame.draw.rect(screen, (80, 165, 255), (heal_x, heal_y, int(heal_w * heal_progress), heal_h))
        pygame.draw.rect(screen, WHITE, (heal_x, heal_y, heal_w, heal_h), 1)

    for effect in class_skill_effects:
        etype = effect.get("type")
        if etype == "expelliarmus":
            prog = 1.0 - max(0.0, effect["life"]) / 0.45
            rad = int(18 + prog * 135)
            pygame.draw.circle(screen, ORANGE, (effect["x"], effect["y"]), rad, 4)
            pygame.draw.circle(screen, YELLOW, (effect["x"], effect["y"]), max(4, rad - 14), 2)
        elif etype == "ricochet_spark":
            prog = 1.0 - max(0.0, effect["life"]) / 0.22
            rad = int(4 + prog * 14)
            pygame.draw.circle(screen, (150, 230, 255), (effect["x"], effect["y"]), rad, 2)
        elif etype == "knight_shield_bash":
            prog = 1.0 - max(0.0, effect["life"]) / 0.35
            radius = int(18 + 62 * prog)
            pygame.draw.circle(screen, (170, 215, 255), (effect["x"], effect["y"]), radius, 3)
            ang = effect.get("angle", 0.0)
            end = (effect["x"] + int(math.cos(ang) * radius), effect["y"] + int(math.sin(ang) * radius))
            pygame.draw.line(screen, WHITE, (effect["x"], effect["y"]), end, 4)

    for item in floating_texts:
        draw_text(item["text"], item["x"], item["y"], item["color"], small_font)
    draw_critical_effects()


def update_floating_texts(dt):
    for item in floating_texts[:]:
        item["y"] -= 35 * dt
        item["life"] -= dt
        if item["life"] <= 0:
            floating_texts.remove(item)


# ============================================================
# MAIN LOOP
# ============================================================
running = True

async def main():
    global app_state, assassin_invis_timer, assassin_shadow_cd, assassin_skill_cd, attack_cooldown, attack_visual_timer, can_dash, can_sprint, class_gate_open, damage_cooldown, dash_direction, dash_invuln, dash_recovery, dash_timer, display_score, dt, effect, event, gate, heal_amt, height, keys, knight_combo_step, knight_combo_timer, knight_lunge_timer, knight_parry_cd, knight_parry_timer, knight_shield_cd, last_move_angle, length, menu_rect, ml, mode, monster_spawn_timer, move_len, move_speed, move_x, move_y, mx, my, next_milestone, now, obs, obstacles, old_invis, on_ground, pad, plate, player_hp, player_slow_timer, portal, quit_rect, resume_rect, rogue_elapsed, running, score, space_down, space_hold_time, spawn_timer, speed, sprinting, stamina, start_rect, velocity_y, vulleye_ammo, vulleye_reload_timer, vulleye_s1_cd, vulleye_s2_cd, vulleye_ult_cd, vulleye_ult_wave_timer, vulleye_ult_waves_left, wave_idx, wizard_skill_cd
    while running:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
                continue

            if app_state == APP_MENU:
                if event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    reset_game()
                    app_state = APP_PLAYING
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    start_rect = pygame.Rect(WIDTH // 2 - 125, 330, 250, 58)
                    quit_rect = pygame.Rect(WIDTH // 2 - 125, 405, 250, 52)
                    if start_rect.collidepoint(event.pos):
                        reset_game()
                        app_state = APP_PLAYING
                    elif quit_rect.collidepoint(event.pos):
                        running = False
                continue

            if app_state == APP_PAUSED:
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    app_state = APP_PLAYING
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    resume_rect = pygame.Rect(WIDTH // 2 - 125, HEIGHT // 2 - 35, 250, 52)
                    menu_rect = pygame.Rect(WIDTH // 2 - 125, HEIGHT // 2 + 35, 250, 48)
                    if resume_rect.collidepoint(event.pos):
                        app_state = APP_PLAYING
                    elif menu_rect.collidepoint(event.pos):
                        app_state = APP_MENU
                continue

            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE and mode != GAME_OVER:
                    app_state = APP_PAUSED
                    space_down = False
                    sprinting = False
                    continue
                if mode == DINO and event.key == pygame.K_SPACE and on_ground:
                    velocity_y = jump_power
                    on_ground = False
                    if dino_jump_sound is not None:
                        dino_jump_sound.play()
                elif mode in (ROGUE, BOSS):
                    if event.key == pygame.K_UP:
                        trigger_class_skill("up")
                    elif event.key == pygame.K_DOWN:
                        trigger_class_skill("down")
                    elif event.key == pygame.K_RIGHT:
                        trigger_class_skill("right")
                    elif event.key == pygame.K_SPACE and spell_clash is not None:
                        now = pygame.time.get_ticks() / 1000.0
                        if not getattr(event, "repeat", False) and (now - spell_clash["last_tap"] > 0.025):
                            spell_clash["player"] = min(100.0, spell_clash["player"] + 5.0)
                            spell_clash["last_tap"] = now
                    elif event.key == pygame.K_SPACE and not space_down:
                        space_down = True
                        space_hold_time = 0.0
                        sprinting = False
                    elif event.key == pygame.K_LEFT and attack_cooldown <= 0:
                        if player_hitstun <= 0 and dash_recovery <= 0 and not healing_active and not assassin_shadow_active:
                            if attack():
                                attack_cooldown = 0.35
                    elif event.key == pygame.K_r and selected_class == "Vulleye":
                        start_vulleye_reload()
                    elif event.key == pygame.K_e:
                        use_potion()
                elif mode == CLASS_SELECT:
                    if event.key == pygame.K_e and class_gate_open:
                        leave_class_room()
                elif mode == UPGRADE:
                    if event.key == pygame.K_e:
                        enter_class_room()
                if event.key == pygame.K_r and mode == GAME_OVER and checkpoint is not None:
                    restore_checkpoint()
                elif event.key == pygame.K_d and mode == GAME_OVER:
                    reset_game()

            elif event.type == pygame.KEYUP and event.key == pygame.K_SPACE:
                if spell_clash is not None:
                    space_down = False
                    sprinting = False
                elif space_down and not sprinting and mode in (ROGUE, BOSS):
                    can_dash = (
                        stamina >= dash_cost
                        and dash_recovery <= 0
                        and dash_timer <= 0
                        and player_hitstun <= 0
                        and not healing_active
                        and not assassin_shadow_active
                    )
                    if can_dash:
                        stamina -= dash_cost
                        dash_timer = 0.18
                        dash_recovery = 0.34
                        dash_invuln = 0.16
                        mx = int(pygame.key.get_pressed()[pygame.K_d]) - int(pygame.key.get_pressed()[pygame.K_a])
                        my = int(pygame.key.get_pressed()[pygame.K_s]) - int(pygame.key.get_pressed()[pygame.K_w])
                        ml = math.hypot(mx, my)
                        if ml == 0:
                            mx, my = 1, 0
                        else:
                            mx, my = mx / ml, my / ml
                        dash_direction = (mx, my)
                space_down = False
                sprinting = False

        if app_state == APP_MENU:
            draw_main_menu(pygame.mouse.get_pos())
            pygame.display.flip()
            await asyncio.sleep(0)
            continue
        if app_state == APP_PAUSED:
            draw_pause_menu(pygame.mouse.get_pos())
            pygame.display.flip()
            await asyncio.sleep(0)
            continue

        keys = pygame.key.get_pressed()

        # --------------------------------------------------------
        # WORLD 1: DINO RUNNER
        # --------------------------------------------------------
        if mode == DINO:
            screen.fill(WHITE)
            velocity_y += gravity
            dino.y += int(velocity_y)
            if dino.bottom >= GROUND_Y:
                dino.bottom = GROUND_Y
                velocity_y = 0
                on_ground = True

            score += 1
            display_score = score // 10
            speed = min(12, 6 + display_score // 500)

            if display_score >= next_milestone:
                if portal is None and random.random() < 0.45:
                    portal = pygame.Rect(WIDTH, GROUND_Y - 100, 55, 100)
                next_milestone += 100

            spawn_timer += 1
            if spawn_timer > random.randint(65, 110):
                height = random.randint(35, 55)
                obstacles.append(pygame.Rect(WIDTH, GROUND_Y - height, 25, height))
                spawn_timer = 0

            for obs in obstacles:
                obs.x -= speed
            obstacles = [obs for obs in obstacles if obs.right > 0]

            if portal:
                portal.x -= speed
                if dino.colliderect(portal):
                    enter_rogue_world()

            for obs in obstacles:
                if dino.colliderect(obs):
                    mode = GAME_OVER

            pygame.draw.line(screen, (130, 130, 130), (0, GROUND_Y), (WIDTH, GROUND_Y), 3)
            pygame.draw.rect(screen, GREEN, dino)
            pygame.draw.circle(screen, BLACK, (dino.x + 30, dino.y + 10), 4)
            for obs in obstacles:
                pygame.draw.rect(screen, GREEN, obs)
            if portal:
                pygame.draw.ellipse(screen, (65, 20, 100), portal.inflate(14, 14))
                pygame.draw.ellipse(screen, PURPLE, portal)
                pygame.draw.ellipse(screen, (220, 150, 255), portal.inflate(-16, -12), 4)
                draw_text("PORTAL!", portal.x - 10, portal.y - 30, PURPLE)
            draw_text("Score: " + str(display_score), WIDTH - 180, 20, BLACK)
            draw_text("Portal chance: 45% / 100 score", 15, 20, PURPLE, small_font)

        # --------------------------------------------------------
        # WORLD 2: ROGUELIKE
        # --------------------------------------------------------
        elif mode in (ROGUE, BOSS):
            rogue_elapsed += dt
            attack_cooldown = max(0.0, attack_cooldown - dt)
            damage_cooldown = max(0.0, damage_cooldown - dt)
            attack_visual_timer = max(0.0, attack_visual_timer - dt)
            player_slow_timer = max(0.0, player_slow_timer - dt)
            # Mana is intentionally unused; Knight's combo no longer consumes it.

            # Class timers
            if knight_combo_step > 0:
                knight_combo_timer -= dt
                if knight_combo_timer <= 0:
                    knight_combo_step = 0
                    knight_combo_timer = 0.0
            knight_lunge_timer = max(0.0, knight_lunge_timer - dt)
            knight_shield_cd = max(0.0, knight_shield_cd - dt)
            knight_parry_cd = max(0.0, knight_parry_cd - dt)
            if knight_parry_timer > 0:
                knight_parry_timer -= dt
                if knight_parry_timer <= 0:
                    knight_parry_timer = 0.0
                    if not knight_parry_triggered:
                        heal_amt = max_hp * 0.18
                        player_hp = min(max_hp, player_hp + heal_amt)
                        add_text(f"PARRY HEAL +{int(heal_amt)}", player.x - 25, player.y - 26, GREEN)

            vulleye_s1_cd = max(0.0, vulleye_s1_cd - dt)
            vulleye_s2_cd = max(0.0, vulleye_s2_cd - dt)
            vulleye_ult_cd = max(0.0, vulleye_ult_cd - dt)
            if vulleye_ult_waves_left > 0:
                vulleye_ult_wave_timer -= dt
                if vulleye_ult_wave_timer <= 0:
                    wave_idx = 3 - vulleye_ult_waves_left
                    _spawn_vulleye_ultimate_wave(wave_idx)
                    vulleye_ult_waves_left -= 1
                    vulleye_ult_wave_timer = 0.22

            old_invis = assassin_invis_timer
            assassin_invis_timer = max(0.0, assassin_invis_timer - dt)
            if old_invis > 0 and assassin_invis_timer <= 0:
                assassin_skill_cd = max(assassin_skill_cd, 15.0)
            if not assassin_shadow_active:
                assassin_shadow_cd = max(0.0, assassin_shadow_cd - dt)
            if vulleye_reload_timer > 0:
                vulleye_reload_timer = max(0.0, vulleye_reload_timer - dt)
                if vulleye_reload_timer <= 0:
                    vulleye_ammo = vulleye_max_ammo
                    add_text("KNIVES RELOADED", player.x - 25, player.y - 24, GREEN)
            wizard_skill_cd = max(0.0, wizard_skill_cd - dt)
            update_assassin_shadows(dt)

            update_player_recovery(dt)

            move_x = int(keys[pygame.K_d]) - int(keys[pygame.K_a])
            move_y = int(keys[pygame.K_s]) - int(keys[pygame.K_w])
            move_len = math.hypot(move_x, move_y)
            if move_len:
                move_x, move_y = move_x / move_len, move_y / move_len
                last_move_angle = math.atan2(move_y, move_x)
            dash_timer = max(0.0, dash_timer - dt)
            dash_recovery = max(0.0, dash_recovery - dt)
            dash_invuln = max(0.0, dash_invuln - dt)
            if space_down:
                space_hold_time += dt
                can_sprint = (
                    space_hold_time >= 0.16
                    and stamina > 0
                    and player_hitstun <= 0
                    and not healing_active
                    and dash_recovery <= 0
                )
                if can_sprint:
                    sprinting = True
            move_speed = player_base_speed
            if spell_clash is not None or assassin_shadow_active:
                move_x = move_y = 0
            if player_hitstun > 0:
                move_speed *= 0.48
            elif healing_active:
                move_speed *= 0.62
            elif dash_timer > 0:
                move_speed = 650.0
                move_x, move_y = dash_direction
            elif sprinting and stamina > 0 and move_len > 0:
                move_speed *= 1.30
                stamina = max(0.0, stamina - sprint_drain * dt)
                if stamina <= 0:
                    sprinting = False
            else:
                stamina = min(max_stamina, stamina + stamina_regen * dt)

            if player_slow_timer > 0:
                move_speed *= 0.60
            if knight_lunge_timer > 0:
                move_x, move_y = knight_lunge_direction
                move_speed = max(move_speed, 285.0)

            player.x += round(move_x * move_speed * dt)
            player.y += round(move_y * move_speed * dt)
            player.clamp_ip(screen.get_rect())

            update_projectiles(dt)

            if mode == ROGUE:
                monster_spawn_timer += dt
                if monster_spawn_timer >= 1.3:
                    if len(monsters) < max_monsters:
                        spawn_monster()
                    monster_spawn_timer = 0.0
                update_monsters(dt)
            elif mode == BOSS:
                update_boss(dt)

            for effect in class_skill_effects[:]:
                effect["life"] -= dt
                if effect["life"] <= 0:
                    class_skill_effects.remove(effect)

            collect_drops()
            update_floating_texts(dt)
            update_critical_effects(dt)
            draw_rogue_world()

        # --------------------------------------------------------
        # CLASS SELECTION / UPGRADE ROOMS
        # --------------------------------------------------------
        elif mode == CLASS_SELECT:
            move_x = int(keys[pygame.K_d]) - int(keys[pygame.K_a])
            move_y = int(keys[pygame.K_s]) - int(keys[pygame.K_w])
            length = math.hypot(move_x, move_y)
            if length:
                player.x += round(move_x / length * 210 * dt)
                player.y += round(move_y / length * 210 * dt)
            player.clamp_ip(screen.get_rect())
            for pad in class_pads:
                plate = pygame.Rect(pad["rect"].centerx - 35, pad["rect"].bottom + 34, 70, 17)
                if player.colliderect(plate):
                    apply_class(pad["name"], preserve_progress=True)
                    class_gate_open = True
            gate = pygame.Rect(WIDTH // 2 - 55, HEIGHT - 85, 110, 70)
            if class_gate_open and player.colliderect(gate):
                leave_class_room()
            draw_class_room()

        elif mode == UPGRADE:
            move_x = int(keys[pygame.K_d]) - int(keys[pygame.K_a])
            move_y = int(keys[pygame.K_s]) - int(keys[pygame.K_w])
            length = math.hypot(move_x, move_y)
            if length:
                player.x += round(move_x / length * 210 * dt)
                player.y += round(move_y / length * 210 * dt)
            player.clamp_ip(screen.get_rect())
            gate = pygame.Rect(WIDTH // 2 - 65, HEIGHT // 2 - 20, 130, 170)
            if player.colliderect(gate):
                enter_class_room()
            draw_upgrade_room()

        # --------------------------------------------------------
        # GAME OVER
        # --------------------------------------------------------
        if player_hp <= 0 and mode in (ROGUE, BOSS):
            mode = GAME_OVER

        if mode == GAME_OVER:
            screen.fill(BLACK)
            draw_text("GAME OVER", WIDTH // 2 - 130, HEIGHT // 2 - 70, RED, big_font)
            if checkpoint is not None:
                draw_text(
                    "R: Return to Class Selection (Load Checkpoint)",
                    WIDTH // 2 - 220, HEIGHT // 2, WHITE
                )
                draw_text(
                    "D: Restart Dino Runner",
                    WIDTH // 2 - 180, HEIGHT // 2 + 38, WHITE
                )
            else:
                draw_text(
                    "D: Start a new Dino Runner run",
                    WIDTH // 2 - 175, HEIGHT // 2, WHITE
                )

        pygame.display.flip()
        await asyncio.sleep(0)  # Yield to the browser every frame.


asyncio.run(main())
