import json
from decimal import Decimal
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST
from ..models import Character, Merchant

@require_POST
def transfer_currency(request):
    """
    Transfer currency between entities (Player to Player, or GM 'Loot' generation).
    Expects JSON: { 
        "source_type": "character"|"merchant"|"system", 
        "source_id": uuid, 
        "target_type": "character"|"merchant", 
        "target_id": uuid,
        "currency_key": "gp", 
        "amount": 100 
    }
    """
    try:
        data = json.loads(request.body)
        source_type = data.get('source_type')
        source_id = data.get('source_id')
        target_type = data.get('target_type')
        target_id = data.get('target_id')
        currency = data.get('currency_key', 'gp')
        amount = Decimal(str(data.get('amount', 0)))
    except (ValueError, json.JSONDecodeError):
        return JsonResponse({'error': 'Invalid JSON format'}, status=400)

    if amount <= 0:
         return JsonResponse({'error': 'Amount must be positive'}, status=400)

    # 1. Resolve Target
    target = None
    if target_type == 'character':
        target = get_object_or_404(Character, pk=target_id)
    elif target_type == 'merchant':
        target = get_object_or_404(Merchant, pk=target_id)
    else:
        return JsonResponse({'error': 'Invalid target type'}, status=400)

    # 2. Resolve Source & Deduct (if not 'system')
    if source_type != 'system':
        source = None
        if source_type == 'character':
            source = get_object_or_404(Character, pk=source_id)
        elif source_type == 'merchant':
            source = get_object_or_404(Merchant, pk=source_id)
        
        # Check Balance
        current_source_bal = Decimal(str(source.wallet.get(currency, 0)))
        if current_source_bal < amount:
            return JsonResponse({'error': f'Insufficient {currency}'}, status=400)
            
        # Deduct
        source.wallet[currency] = float(current_source_bal - amount)
        source.save()

    # 3. Add to Target
    current_target_bal = Decimal(str(target.wallet.get(currency, 0)))
    target.wallet[currency] = float(current_target_bal + amount)
    target.save()

    return JsonResponse({
        'status': 'success', 
        'message': f'Transferred {amount} {currency}',
        'target_new_balance': target.wallet[currency]
    })
