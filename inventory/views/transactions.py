from decimal import Decimal
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST
from ..models import Character, Merchant, InventoryItem, Transaction, TransactionLineItem

@transaction.atomic
@require_POST
def buy_item_from_merchant(request, character_id, merchant_id, item_id, quantity):
    """
    Character buys item(s) from Merchant.
    """
    character = get_object_or_404(Character, pk=character_id)
    merchant = get_object_or_404(Merchant, pk=merchant_id)
    item_to_buy = get_object_or_404(InventoryItem, pk=item_id, merchant=merchant)
    
    quantity = int(quantity)
    if quantity <= 0:
        return JsonResponse({'error': 'Invalid quantity'}, status=400)
    
    if item_to_buy.quantity < quantity:
        return JsonResponse({'error': 'Merchant does not have enough stock'}, status=400)

    # 1. Calculate Price
    base_cost = item_to_buy.template.base_cost
    markup = merchant.price_markup
    price_per_unit = base_cost * markup
    total_cost = price_per_unit * Decimal(quantity)
    
    # 2. Check Funds
    character_funds = Decimal(character.wallet.get('total_value', 0))
    if character_funds < total_cost:
        return JsonResponse({'error': 'Insufficient funds'}, status=400)

    # 3. Transfer Funds
    character.wallet['total_value'] = float(character_funds - total_cost)
    character.save()
    
    merchant_funds = Decimal(merchant.wallet.get('total_value', 0))
    merchant.wallet['total_value'] = float(merchant_funds + total_cost)
    merchant.save()

    # 4. Transfer Item
    if item_to_buy.quantity == quantity:
        item_to_buy.merchant = None
        item_to_buy.character = character
        item_to_buy.inside_container = None 
        item_to_buy.save()
    else:
        item_to_buy.quantity -= quantity
        item_to_buy.save()
        
        InventoryItem.objects.create(
            template=item_to_buy.template,
            character=character,
            merchant=None,
            quantity=quantity,
            custom_name=item_to_buy.custom_name,
            override_weight=item_to_buy.override_weight
        )

    # 5. Ledger
    trans = Transaction.objects.create(
        game=character.game,
        character=character,
        merchant=merchant,
        transaction_type='buy',
        total_value_exchanged=total_cost
    )
    
    TransactionLineItem.objects.create(
        transaction=trans,
        item_template=item_to_buy.template,
        item_name_snapshot=item_to_buy.name,
        quantity=quantity,
        price_per_unit=price_per_unit
    )

    return JsonResponse({'status': 'success', 'transaction_id': str(trans.id)})

@transaction.atomic
@require_POST
def sell_item_to_merchant(request, character_id, merchant_id, item_id, quantity):
    """
    Character sells item(s) to Merchant.
    """
    character = get_object_or_404(Character, pk=character_id)
    merchant = get_object_or_404(Merchant, pk=merchant_id)
    item_to_sell = get_object_or_404(InventoryItem, pk=item_id, character=character)
    
    quantity = int(quantity)
    if quantity <= 0 or item_to_sell.quantity < quantity:
        return JsonResponse({'error': 'Invalid quantity'}, status=400)

    # 1. Calculate Price
    base_cost = item_to_sell.template.base_cost
    markdown = merchant.price_markdown
    price_per_unit = base_cost * markdown
    total_sale_value = price_per_unit * Decimal(quantity)
    
    # 2. Check Merchant Funds
    merchant_funds = Decimal(merchant.wallet.get('total_value', 0))
    if merchant_funds < total_sale_value:
        return JsonResponse({'error': 'Merchant has insufficient funds'}, status=400)

    # 3. Transfer Funds
    merchant.wallet['total_value'] = float(merchant_funds - total_sale_value)
    merchant.save()
    
    character_funds = Decimal(character.wallet.get('total_value', 0))
    character.wallet['total_value'] = float(character_funds + total_sale_value)
    character.save()

    # 4. Transfer Item
    if item_to_sell.quantity == quantity:
        item_to_sell.character = None
        item_to_sell.merchant = merchant
        item_to_sell.equipped_slot = None
        item_to_sell.inside_container = None
        item_to_sell.save()
    else:
        item_to_sell.quantity -= quantity
        item_to_sell.save()
        
        InventoryItem.objects.create(
            template=item_to_sell.template,
            character=None,
            merchant=merchant,
            quantity=quantity,
            custom_name=item_to_sell.custom_name
        )

    # 5. Ledger
    trans = Transaction.objects.create(
        game=character.game,
        character=character,
        merchant=merchant,
        transaction_type='sell',
        total_value_exchanged=total_sale_value
    )
    
    TransactionLineItem.objects.create(
        transaction=trans,
        item_template=item_to_sell.template,
        item_name_snapshot=item_to_sell.name,
        quantity=quantity,
        price_per_unit=price_per_unit
    )

    return JsonResponse({'status': 'success', 'transaction_id': str(trans.id)})
