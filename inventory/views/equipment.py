from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST
from ..models import InventoryItem, EquipmentSlotType

@require_POST
def equip_item(request, item_id, slot_id):
    """
    Equip an item into a specific slot.
    Checks: Item compatibility, slot availability, and container restrictions.
    """
    item = get_object_or_404(InventoryItem, pk=item_id)
    slot = get_object_or_404(EquipmentSlotType, pk=slot_id)
    
    # 1. Ownership Check
    if not item.character:
        return JsonResponse({'error': 'Item must belong to a character to be equipped.'}, status=400)
    
    # 2. Logic: Must be in root inventory to equip (usually)
    if item.inside_container:
        return JsonResponse({'error': 'Cannot equip item while it is inside a container. Move to root first.'}, status=400)

    # 3. Apply Slot
    item.equipped_slot = slot
    
    try:
        item.full_clean() # Runs the models.py validation (Slot max quantity, type compatibility)
        item.save()
    except ValidationError as e:
        return JsonResponse({'error': e.message_dict}, status=400)

    return JsonResponse({'status': 'success', 'message': f'Equipped {item.name} to {slot.name}'})


@require_POST
def unequip_item(request, item_id):
    """
    Unequip an item (return to root inventory state).
    """
    item = get_object_or_404(InventoryItem, pk=item_id)
    
    if not item.equipped_slot:
        return JsonResponse({'error': 'Item is not equipped.'}, status=400)
        
    item.equipped_slot = None
    item.save()
    
    return JsonResponse({'status': 'success', 'message': f'Unequipped {item.name}'})
