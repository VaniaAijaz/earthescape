"""
EarthScape Email Notification Utilities
========================================
Two public functions:

    send_climate_alert_email(alerts)
        → Sends a digest of new Critical/Warning alerts to all admins.
          `alerts` is a list of dicts with keys:
          location, severity, alert_code, message, temperature,
          humidity, co2, detected_at

    send_analyst_activation_email(analyst_user)
        → Notifies an analyst that their account has been activated
          and they can now log in.

Both functions are silent on failure (they log to stderr) so that
a broken mail config never crashes the main request cycle.
"""

import logging
from django.core.mail import EmailMultiAlternatives
from django.conf import settings
from django.contrib.auth.models import User

logger = logging.getLogger(__name__)

# ── Shared colour palette (matches EarthScape green theme) ─────────────
_GREEN_DARK  = "#1e4a1e"
_GREEN_MID   = "#2d6a2d"
_GREEN_LIGHT = "#a8e090"
_BG          = "#f4f0e8"
_RED         = "#c0392b"
_ORANGE      = "#d4a020"
_BORDER      = "#d4ccb8"


# ── Shared HTML wrapper ─────────────────────────────────────────────────
def _wrap(body_html: str, preview_text: str = "") -> str:
    """Wrap body content in a full branded HTML email shell."""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>EarthScape</title>
</head>
<body style="margin:0;padding:0;background:{_BG};font-family:'Helvetica Neue',Helvetica,Arial,sans-serif;color:#1a2e1a;">
{f'<div style="display:none;max-height:0;overflow:hidden;">{preview_text}</div>' if preview_text else ''}

<!-- Outer table -->
<table width="100%" cellpadding="0" cellspacing="0" border="0" style="background:{_BG};padding:40px 16px;">
<tr><td align="center">

  <!-- Card -->
  <table width="600" cellpadding="0" cellspacing="0" border="0"
         style="max-width:600px;width:100%;background:#ffffff;border-radius:20px;
                border:1.5px solid {_BORDER};overflow:hidden;">

    <!-- Header -->
    <tr>
      <td style="background:{_GREEN_DARK};padding:32px 40px;text-align:center;">
        <table cellpadding="0" cellspacing="0" border="0" align="center">
          <tr>
            <td style="padding-right:12px;">
              <!-- Globe SVG icon -->
              <svg width="40" height="40" viewBox="0 0 42 42" fill="none"
                   xmlns="http://www.w3.org/2000/svg">
                <circle cx="21" cy="21" r="17" stroke="{_GREEN_LIGHT}"
                        stroke-width="1.8" fill="none"/>
                <ellipse cx="21" cy="21" rx="7.5" ry="17" stroke="{_GREEN_LIGHT}"
                         stroke-width="1.3" fill="none"/>
                <line x1="4" y1="21" x2="38" y2="21" stroke="{_GREEN_LIGHT}"
                      stroke-width="1.3"/>
                <path d="M5 15 Q21 18 37 15" stroke="{_GREEN_LIGHT}"
                      stroke-width="1" fill="none"/>
                <path d="M5 27 Q21 24 37 27" stroke="{_GREEN_LIGHT}"
                      stroke-width="1" fill="none"/>
                <path d="M30 7 Q38 7 36 16 Q30 13 30 7Z"
                      fill="#c8f090" opacity="0.9"/>
              </svg>
            </td>
            <td style="text-align:left;">
              <div style="font-size:22px;color:#e8f5e0;letter-spacing:1px;
                          font-family:Georgia,serif;">EARTH</div>
              <div style="font-size:22px;color:{_GREEN_LIGHT};
                          font-style:italic;font-family:Georgia,serif;
                          margin-top:-4px;">Scape</div>
            </td>
          </tr>
        </table>
        <div style="font-size:11px;color:#5a8a5a;letter-spacing:2px;
                    text-transform:uppercase;margin-top:12px;">
          Climate Intelligence Platform
        </div>
      </td>
    </tr>

    <!-- Body -->
    <tr>
      <td style="padding:40px 40px 32px;">
        {body_html}
      </td>
    </tr>

    <!-- Footer -->
    <tr>
      <td style="background:#f8f6f0;border-top:1px solid {_BORDER};
                 padding:24px 40px;text-align:center;">
        <p style="margin:0;font-size:12px;color:#8a9a8a;line-height:1.6;">
          This is an automated notification from
          <strong style="color:{_GREEN_MID};">EarthScape</strong>.<br>
          Please do not reply to this email.
        </p>
        <p style="margin:12px 0 0;font-size:11px;color:#aaaaaa;">
          © 2026 EarthScape Climate Intelligence
        </p>
      </td>
    </tr>

  </table>
  <!-- /Card -->

</td></tr>
</table>
<!-- /Outer table -->

</body>
</html>"""


# ── Severity badge helper ───────────────────────────────────────────────
def _severity_badge(severity: str) -> str:
    colour = _RED if severity == "Critical" else _ORANGE
    return (
        f'<span style="display:inline-block;padding:3px 12px;'
        f'background:{colour};color:#fff;border-radius:50px;'
        f'font-size:11px;font-weight:700;letter-spacing:0.8px;'
        f'text-transform:uppercase;">{severity}</span>'
    )


# ── 1. Climate alert digest email ──────────────────────────────────────
def send_climate_alert_email(new_alerts: list) -> None:
    """
    Send a digest of freshly generated climate alerts to every admin.

    Parameters
    ----------
    new_alerts : list of dict
        Each dict must have: location, severity, alert_code,
        message, temperature, humidity, co2, detected_at
    """
    if not new_alerts:
        return

    # Collect admin email addresses
    admin_emails = list(
        User.objects.filter(is_superuser=True, is_active=True)
        .exclude(email="")
        .values_list("email", flat=True)
        .distinct()
    )

    if not admin_emails:
        logger.warning("send_climate_alert_email: no admin emails found.")
        return

    critical = [a for a in new_alerts if a.get("severity") == "Critical"]
    warning  = [a for a in new_alerts if a.get("severity") != "Critical"]

    subject_prefix = "🚨 CRITICAL" if critical else "⚠️ Warning"
    subject = (
        f"{subject_prefix} — {len(new_alerts)} New Climate Alert"
        f"{'s' if len(new_alerts) > 1 else ''} · EarthScape"
    )

    # Build alert rows HTML
    def _alert_rows(alerts):
        rows = ""
        for a in alerts:
            detected = a.get("detected_at", "")
            if hasattr(detected, "strftime"):
                detected = detected.strftime("%Y-%m-%d %H:%M")

            rows += f"""
            <tr>
              <td style="padding:16px 20px;border-bottom:1px solid #f0ece4;
                         font-size:14px;font-weight:600;color:#1a3a1a;
                         white-space:nowrap;">
                {a.get('location','—')}
              </td>
              <td style="padding:16px 12px;border-bottom:1px solid #f0ece4;">
                {_severity_badge(a.get('severity','Info'))}
              </td>
              <td style="padding:16px 12px;border-bottom:1px solid #f0ece4;
                         font-size:13px;color:#3a5a3a;line-height:1.5;">
                {a.get('message','')}
              </td>
              <td style="padding:16px 12px;border-bottom:1px solid #f0ece4;
                         font-size:12px;color:#8a9a8a;white-space:nowrap;">
                {detected}
              </td>
              <td style="padding:16px 12px;border-bottom:1px solid #f0ece4;
                         font-size:12px;color:#5a7a5a;white-space:nowrap;">
                {a.get('temperature','—')}°C &nbsp;|&nbsp;
                {a.get('humidity','—')}% &nbsp;|&nbsp;
                {a.get('co2','—')} ppm
              </td>
            </tr>"""
        return rows

    all_rows = _alert_rows(critical) + _alert_rows(warning)

    summary_bar = f"""
    <table cellpadding="0" cellspacing="0" border="0" width="100%"
           style="margin-bottom:28px;">
      <tr>
        <td align="center" style="padding:0 8px;">
          <div style="background:#fef2f2;border:1.5px solid #fca5a5;
                      border-radius:14px;padding:18px 24px;text-align:center;">
            <div style="font-size:36px;font-family:Georgia,serif;
                        color:{_RED};line-height:1;">{len(critical)}</div>
            <div style="font-size:11px;font-weight:700;letter-spacing:1px;
                        text-transform:uppercase;color:#9a4040;margin-top:4px;">
              Critical
            </div>
          </div>
        </td>
        <td align="center" style="padding:0 8px;">
          <div style="background:#fffbeb;border:1.5px solid #fcd34d;
                      border-radius:14px;padding:18px 24px;text-align:center;">
            <div style="font-size:36px;font-family:Georgia,serif;
                        color:{_ORANGE};line-height:1;">{len(warning)}</div>
            <div style="font-size:11px;font-weight:700;letter-spacing:1px;
                        text-transform:uppercase;color:#8a6020;margin-top:4px;">
              Warning
            </div>
          </div>
        </td>
        <td align="center" style="padding:0 8px;">
          <div style="background:#f0fdf4;border:1.5px solid #86efac;
                      border-radius:14px;padding:18px 24px;text-align:center;">
            <div style="font-size:36px;font-family:Georgia,serif;
                        color:{_GREEN_MID};line-height:1;">{len(new_alerts)}</div>
            <div style="font-size:11px;font-weight:700;letter-spacing:1px;
                        text-transform:uppercase;color:#2d6a2d;margin-top:4px;">
              Total New
            </div>
          </div>
        </td>
      </tr>
    </table>"""

    body_html = f"""
    <h2 style="font-family:Georgia,serif;font-size:28px;font-weight:400;
               letter-spacing:-0.5px;color:#1a3a1a;margin:0 0 8px;">
      Climate Alert Notification
    </h2>
    <p style="font-size:14px;color:#6a8a6a;margin:0 0 28px;line-height:1.6;">
      The following new climate alerts were detected by the EarthScape
      monitoring engine and require your attention.
    </p>

    {summary_bar}

    <!-- Alert table -->
    <table cellpadding="0" cellspacing="0" border="0" width="100%"
           style="border:1.5px solid {_BORDER};border-radius:14px;
                  overflow:hidden;font-family:inherit;">
      <thead>
        <tr style="background:#f8f6f0;">
          <th style="padding:12px 20px;text-align:left;font-size:11px;
                     font-weight:700;letter-spacing:1.5px;text-transform:uppercase;
                     color:#8a9a8a;border-bottom:1px solid {_BORDER};">
            Location
          </th>
          <th style="padding:12px 12px;text-align:left;font-size:11px;
                     font-weight:700;letter-spacing:1.5px;text-transform:uppercase;
                     color:#8a9a8a;border-bottom:1px solid {_BORDER};">
            Severity
          </th>
          <th style="padding:12px 12px;text-align:left;font-size:11px;
                     font-weight:700;letter-spacing:1.5px;text-transform:uppercase;
                     color:#8a9a8a;border-bottom:1px solid {_BORDER};">
            Message
          </th>
          <th style="padding:12px 12px;text-align:left;font-size:11px;
                     font-weight:700;letter-spacing:1.5px;text-transform:uppercase;
                     color:#8a9a8a;border-bottom:1px solid {_BORDER};">
            Detected At
          </th>
          <th style="padding:12px 12px;text-align:left;font-size:11px;
                     font-weight:700;letter-spacing:1.5px;text-transform:uppercase;
                     color:#8a9a8a;border-bottom:1px solid {_BORDER};">
            Readings
          </th>
        </tr>
      </thead>
      <tbody>
        {all_rows}
      </tbody>
    </table>

    <div style="margin-top:28px;padding:18px 22px;background:#f0fdf4;
                border:1.5px solid #86efac;border-radius:12px;">
      <p style="margin:0;font-size:13px;color:#2d6a2d;line-height:1.6;">
        <strong>Action required:</strong> Log in to the EarthScape
        dashboard to review these alerts and take appropriate action.
      </p>
    </div>"""

    # Plain-text fallback
    text_lines = ["EarthScape — Climate Alert Notification", "=" * 50, ""]
    for a in new_alerts:
        detected = a.get("detected_at", "")
        if hasattr(detected, "strftime"):
            detected = detected.strftime("%Y-%m-%d %H:%M")
        text_lines.append(
            f"[{a.get('severity','Info')}] {a.get('location','?')} — "
            f"{a.get('message','')} (Detected: {detected})"
        )
    text_lines += [
        "",
        "Log in to EarthScape to manage these alerts.",
        "— EarthScape Climate Intelligence"
    ]
    plain_text = "\n".join(text_lines)

    try:
        msg = EmailMultiAlternatives(
            subject=subject,
            body=plain_text,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=admin_emails,
        )
        msg.attach_alternative(
            _wrap(body_html, preview_text=f"{len(new_alerts)} new climate alert(s) detected"),
            "text/html"
        )
        msg.send(fail_silently=False)
        logger.info(
            "Climate alert email sent to %d admin(s): %d alert(s).",
            len(admin_emails), len(new_alerts)
        )
    except Exception as exc:
        logger.error("send_climate_alert_email failed: %s", exc)


# ── 2. Analyst account activated email ─────────────────────────────────
def send_analyst_activation_email(analyst_user) -> None:
    """
    Notify an analyst that their EarthScape account has been activated.

    Parameters
    ----------
    analyst_user : django.contrib.auth.models.User
    """
    if not analyst_user.email:
        logger.warning(
            "send_analyst_activation_email: user %s has no email.",
            analyst_user.username
        )
        return

    full_name = (
        analyst_user.get_full_name() or analyst_user.username
    )

    subject = "✅ Your EarthScape Analyst Account is Now Active"

    body_html = f"""
    <h2 style="font-family:Georgia,serif;font-size:28px;font-weight:400;
               letter-spacing:-0.5px;color:#1a3a1a;margin:0 0 8px;">
      Welcome to EarthScape, {full_name}!
    </h2>
    <p style="font-size:14px;color:#6a8a6a;margin:0 0 28px;line-height:1.6;">
      Great news — your EarthScape Analyst account has been reviewed
      and <strong style="color:{_GREEN_MID};">activated</strong> by an
      administrator. You can now sign in and start working with climate data.
    </p>

    <!-- Account details box -->
    <table cellpadding="0" cellspacing="0" border="0" width="100%"
           style="background:#f8f6f0;border:1.5px solid {_BORDER};
                  border-radius:14px;overflow:hidden;margin-bottom:28px;">
      <tr>
        <td style="padding:24px 28px;">
          <div style="font-size:11px;font-weight:700;letter-spacing:2px;
                      text-transform:uppercase;color:#8a9a8a;margin-bottom:16px;">
            Your Account Details
          </div>
          <table cellpadding="0" cellspacing="0" border="0">
            <tr>
              <td style="font-size:13px;color:#8a9a8a;padding:6px 0;
                         white-space:nowrap;padding-right:20px;">
                Username
              </td>
              <td style="font-size:14px;font-weight:600;color:#1a3a1a;padding:6px 0;">
                {analyst_user.username}
              </td>
            </tr>
            <tr>
              <td style="font-size:13px;color:#8a9a8a;padding:6px 0;
                         padding-right:20px;">
                Role
              </td>
              <td style="font-size:14px;font-weight:600;
                         color:{_GREEN_MID};padding:6px 0;">
                Analyst
              </td>
            </tr>
            <tr>
              <td style="font-size:13px;color:#8a9a8a;padding:6px 0;
                         padding-right:20px;">
                Status
              </td>
              <td style="padding:6px 0;">
                <span style="display:inline-block;padding:3px 12px;
                             background:#dcfce7;color:#166534;border-radius:50px;
                             font-size:11px;font-weight:700;letter-spacing:0.8px;
                             text-transform:uppercase;">
                  Active
                </span>
              </td>
            </tr>
          </table>
        </td>
      </tr>
    </table>

    <!-- Capabilities list -->
    <div style="margin-bottom:28px;">
      <div style="font-size:11px;font-weight:700;letter-spacing:2px;
                  text-transform:uppercase;color:#8a9a8a;margin-bottom:14px;">
        What You Can Do
      </div>
      {"".join(f'''<div style="display:flex;align-items:flex-start;gap:10px;
                               margin-bottom:10px;">
        <div style="width:20px;height:20px;border-radius:50%;
                    background:{_GREEN_DARK};display:flex;align-items:center;
                    justify-content:center;flex-shrink:0;margin-top:1px;">
          <span style="color:{_GREEN_LIGHT};font-size:11px;font-weight:700;">✓</span>
        </div>
        <div style="font-size:14px;color:#3a5a3a;line-height:1.5;">{cap}</div>
      </div>''' for cap in [
          "Upload and validate climate CSV data",
          "Explore interactive analytics and trend charts",
          "Run ML-based temperature predictions",
          "Monitor climate alerts and anomalies",
          "Export filtered climate records as CSV",
      ])}
    </div>

    <div style="margin-top:28px;padding:18px 22px;background:#f0fdf4;
                border:1.5px solid #86efac;border-radius:12px;">
      <p style="margin:0;font-size:13px;color:#2d6a2d;line-height:1.6;">
        Visit the EarthScape platform and sign in with your username
        and the password you set during registration.
      </p>
    </div>"""

    plain_text = (
        f"Welcome to EarthScape, {full_name}!\n\n"
        f"Your Analyst account has been activated.\n"
        f"Username: {analyst_user.username}\n\n"
        f"You can now sign in at the EarthScape platform.\n\n"
        f"— EarthScape Climate Intelligence"
    )

    try:
        msg = EmailMultiAlternatives(
            subject=subject,
            body=plain_text,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[analyst_user.email],
        )
        msg.attach_alternative(
            _wrap(body_html, preview_text="Your EarthScape Analyst account is now active"),
            "text/html"
        )
        msg.send(fail_silently=False)
        logger.info(
            "Activation email sent to analyst: %s <%s>",
            analyst_user.username, analyst_user.email
        )
    except Exception as exc:
        logger.error("send_analyst_activation_email failed: %s", exc)


# ── 3. New analyst registration — notify admins ─────────────────────────
def send_analyst_pending_email(analyst_user) -> None:
    """
    Notify all admins that a new Analyst account is pending approval.

    Parameters
    ----------
    analyst_user : django.contrib.auth.models.User
    """
    admin_emails = list(
        User.objects.filter(is_superuser=True, is_active=True)
        .exclude(email="")
        .values_list("email", flat=True)
        .distinct()
    )

    if not admin_emails:
        return

    full_name = analyst_user.get_full_name() or analyst_user.username
    subject   = f"🔔 New Analyst Registration Pending — {analyst_user.username}"

    body_html = f"""
    <h2 style="font-family:Georgia,serif;font-size:28px;font-weight:400;
               letter-spacing:-0.5px;color:#1a3a1a;margin:0 0 8px;">
      New Analyst Account Pending Approval
    </h2>
    <p style="font-size:14px;color:#6a8a6a;margin:0 0 28px;line-height:1.6;">
      A new Analyst account has been registered on EarthScape and is
      waiting for your approval before the user can sign in.
    </p>

    <table cellpadding="0" cellspacing="0" border="0" width="100%"
           style="background:#f8f6f0;border:1.5px solid {_BORDER};
                  border-radius:14px;overflow:hidden;margin-bottom:28px;">
      <tr>
        <td style="padding:24px 28px;">
          <div style="font-size:11px;font-weight:700;letter-spacing:2px;
                      text-transform:uppercase;color:#8a9a8a;margin-bottom:16px;">
            Registration Details
          </div>
          <table cellpadding="0" cellspacing="0" border="0">
            <tr>
              <td style="font-size:13px;color:#8a9a8a;padding:6px 0;
                         white-space:nowrap;padding-right:24px;">Full Name</td>
              <td style="font-size:14px;font-weight:600;color:#1a3a1a;
                         padding:6px 0;">{full_name}</td>
            </tr>
            <tr>
              <td style="font-size:13px;color:#8a9a8a;padding:6px 0;
                         padding-right:24px;">Username</td>
              <td style="font-size:14px;font-weight:600;color:#1a3a1a;
                         padding:6px 0;">{analyst_user.username}</td>
            </tr>
            <tr>
              <td style="font-size:13px;color:#8a9a8a;padding:6px 0;
                         padding-right:24px;">Email</td>
              <td style="font-size:14px;color:#1a3a1a;padding:6px 0;">
                {analyst_user.email or '—'}</td>
            </tr>
            <tr>
              <td style="font-size:13px;color:#8a9a8a;padding:6px 0;
                         padding-right:24px;">Status</td>
              <td style="padding:6px 0;">
                <span style="display:inline-block;padding:3px 12px;
                             background:#fef3c7;color:#92400e;border-radius:50px;
                             font-size:11px;font-weight:700;letter-spacing:0.8px;
                             text-transform:uppercase;">Pending</span>
              </td>
            </tr>
          </table>
        </td>
      </tr>
    </table>

    <div style="padding:18px 22px;background:#fffbeb;border:1.5px solid #fcd34d;
                border-radius:12px;">
      <p style="margin:0;font-size:13px;color:#92400e;line-height:1.6;">
        <strong>Action required:</strong> Log in to the EarthScape Admin
        panel → User Management to activate or reject this account.
      </p>
    </div>"""

    plain_text = (
        f"New Analyst Registration — EarthScape\n\n"
        f"A new analyst account is pending approval:\n"
        f"Name:     {full_name}\n"
        f"Username: {analyst_user.username}\n"
        f"Email:    {analyst_user.email or '—'}\n\n"
        f"Log in to User Management to activate or reject.\n\n"
        f"— EarthScape Climate Intelligence"
    )

    try:
        msg = EmailMultiAlternatives(
            subject=subject,
            body=plain_text,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=admin_emails,
        )
        msg.attach_alternative(
            _wrap(body_html, preview_text=f"New analyst registration: {analyst_user.username}"),
            "text/html"
        )
        msg.send(fail_silently=False)
        logger.info(
            "Pending analyst notification sent to %d admin(s) for user: %s",
            len(admin_emails), analyst_user.username
        )
    except Exception as exc:
        logger.error("send_analyst_pending_email failed: %s", exc)
