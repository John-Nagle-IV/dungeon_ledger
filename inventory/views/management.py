import json
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST, require_http_methods
from ..models import Character, Merchant, InventoryItem, ItemTemplate

@require_POST
def move_item_to_character(request, item_id, target_character_id):
    """
    Moves an item (and its contents) to a different character's root inventory.
    """
    item = get_object_or_404(InventoryItem, pk=item_id)
    target_char = get_object_or_404(Character, pk=target_character_id)
    
    item.character = target_char
    item.merchant = None
    item.inside_container = None
    item.equipped_slot = None
    
    try:
        item.full_clean()
        item.save()
    except ValidationError as e:
        return JsonResponse({'error': e.message_dict}, status=400)
        
    return JsonResponse({'status': 'success', 'message': f'Moved {item.name} to {target_char.name}'})


@require_POST
def move_item_to_container(request, item_id, target_container_id):
    """
    Moves an item into a container (e.g. Sword -> Backpack).
    """
    item = get_object_or_404(InventoryItem, pk=item_id)
    container = get_object_or_404(InventoryItem, pk=target_container_id)
    
    if not container.template.is_container:
        return JsonResponse({'error': 'Target item is not a container.'}, status=400)
    
    item.inside_container = container
    item.equipped_slot = None
    
    item.character = container.character
    item.merchant = container.merchant
    
    try:
        item.full_clean()
        item.save()
    except ValidationError as e:
        return JsonResponse({'error': e.message_dict}, status=400)
        
    return JsonResponse({'status': 'success', 'message': f'Moved {item.name} into {container.name}'})


@require_POST
def consume_item(request, item_id, quantity):
    """
    Decrements item quantity. Deletes item if quantity reaches 0.
    """
    item = get_object_or_404(InventoryItem, pk=item_id)
    quantity = int(quantity)
    
    if quantity <= 0:
        return JsonResponse({'error': 'Quantity must be positive.'}, status=400)
    
    if item.quantity < quantity:
        return JsonResponse({'error': 'Not enough quantity to consume.'}, status=400)
        
    item.quantity -= quantity
    
    if item.quantity == 0:
        item.delete()
        return JsonResponse({'status': 'success', 'message': 'Item consumed and removed.', 'remaining': 0})
    else:
        item.save()
        return JsonResponse({'status': 'success', 'message': 'Item quantity reduced.', 'remaining': item.quantity})


@require_POST
def create_item(request):
    """
    Admin/GM tool to spawn items.
    """
    try:
        data = json.loads(request.body)
        template_id = data.get('template_id')
        target_type = data.get('target_type')
        target_id = data.get('target_id')
        quantity = int(data.get('quantity', 1))
    except (ValueError, json.JSONDecodeError):
        return JsonResponse({'error': 'Invalid JSON format'}, status=400)
        
    template = get_object_or_404(ItemTemplate, pk=template_id)
    
    new_item = InventoryItem(template=template, quantity=quantity)
    
    if target_type == 'character':
        char = get_object_or_404(Character, pk=target_id)
        new_item.character = char
    elif target_type == 'merchant':
        merch = get_object_or_404(Merchant, pk=target_id)
        new_item.merchant = merch
    else:
        return JsonResponse({'error': 'Invalid target_type. Must be "character" or "merchant".'}, status=400)
        
    try:
        new_item.full_clean()
        new_item.save()
    except ValidationError as e:
        return JsonResponse({'error': e.message_dict}, status=400)
        
    return JsonResponse({'status': 'success', 'item_id': str(new_item.id)})


@require_http_methods(["POST", "PATCH"])
def edit_item(request, item_id):
    """
    Edit item details (Rename, Override Weight).
    """
    item = get_object_or_404(InventoryItem, pk=item_id)
    
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    
    if 'custom_name' in data:
        item.custom_name = data['custom_name']
    
    if 'override_weight' in data:
        try:
            val = data['override_weight']
            item.override_weight = Decimal(str(val)) if val is not None else None
        except:
            return JsonResponse({'error': 'Invalid weight format'}, status=400)
            
    try:
        item.full_clean()
        item.save()
    except ValidationError as e:
        return JsonResponse({'error': e.message_dict}, status=400)
        
    return JsonResponse({'status': 'success', 'message': 'Item updated'})


@require_POST
def drop_item(request, item_id, quantity):
    """
    Remove item from inventory (Drop to ground / Destroy).
    """
    item = get_object_or_404(InventoryItem, pk=item_id)
    quantity = int(quantity)
    
    if quantity <= 0:
        return JsonResponse({'error': 'Quantity must be positive.'}, status=400)
    
    if item.quantity < quantity:
        return JsonResponse({'error': 'Not enough quantity to drop.'}, status=400)
        
    item.quantity -= quantity
    
    if item.quantity == 0:
        item.delete()
        msg = f"Dropped all {item.name}"
        remaining = 0
    else:
        item.save()
        msg = f"Dropped {quantity} x {item.name}"
        remaining = item.quantity

    return JsonResponse({'status': 'success', 'message': msg, 'remaining': remaining})
