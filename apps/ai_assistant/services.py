"""Explainable, local decision support for maintenance triage.

This intentionally produces recommendations rather than autonomous decisions.
It works without an external model and can later be replaced by a reviewed AI API.
"""
from apps.maintenance.models import MaintenanceTicket


SAFETY_TERMS = {
    'fire': 'Possible fire hazard', 'smoke': 'Possible fire or electrical hazard',
    'spark': 'Possible electrical hazard', 'exposed wire': 'Possible electrical hazard',
    'gas leak': 'Possible gas hazard', 'flood': 'Possible flooding hazard',
    'slip': 'Possible slip hazard', 'collapse': 'Possible structural hazard',
    'injury': 'Possible immediate safety risk',
}


def analyze_ticket(ticket):
    score = ticket.priority_suggestion()
    combined = f'{ticket.description} {ticket.safety_concern}'.lower()
    detected_risks = sorted({label for term, label in SAFETY_TERMS.items() if term in combined})
    recommendation = score['suggested']
    if detected_risks and recommendation in {'Low', 'Medium'}:
        recommendation = 'High'

    reasons = []
    if detected_risks:
        reasons.append(f'Safety language detected: {", ".join(detected_risks)}.')
    if ticket.operational_impact in {'Partial Disruption', 'Full Disruption'}:
        reasons.append(f'Operational impact is {ticket.operational_impact.lower()}.')
    if ticket.users_affected > 20:
        reasons.append(f'The report affects {ticket.users_affected} users.')
    if ticket.requester_urgency in {'High', 'Critical'}:
        reasons.append(f'The requester marked the concern as {ticket.requester_urgency.lower()} urgency.')
    if not reasons:
        reasons.append('Current impact and safety indicators do not show an immediate elevated risk.')

    similar = MaintenanceTicket.objects.filter(category=ticket.category).exclude(pk=ticket.pk).count() if ticket.category else 0
    missing = []
    if not ticket.evidence:
        missing.append('supporting photo')
    if not ticket.safety_concern:
        missing.append('explicit safety assessment')
    confidence = min(94, 64 + (8 if ticket.category else 0) + (8 if ticket.asset_id else 0) + (8 if detected_risks else 0) + (6 if ticket.evidence else 0))
    return {
        'priority': recommendation,
        'category': ticket.category or (ticket.issue_category.name if ticket.issue_category_id else 'General'),
        'route': ticket.get_route_type_display(), 'confidence': confidence,
        'reasons': reasons, 'risks': detected_risks, 'similar_count': similar,
        'missing': missing,
        'immediate_action': 'Secure the affected area and notify the responsible officer immediately.' if detected_risks else 'Verify the report details and assign the appropriate technician.',
        'rule_priority': score['suggested'],
    }
