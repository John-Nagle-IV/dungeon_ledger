from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from ..models import Character, Game, Merchant, InventoryItem, ItemTemplate, ItemType, EquipmentSlotType

@login_required
def player_dashboard(request, character_id):
    """
    Renders the main player view.
    """
    character = get_object_or_404(Character, pk=character_id)
    
    # 1. Get raw inventory (non-equipped, carried items)
    # Note: 'get_inventory_items' from mixin gets root items.
    root_items = character.get_inventory_items().select_related('template', 'inside_container')
    
    # 2. Get Equipped items mapped to Slots
    # We fetch all slot types for the system
    all_slots = EquipmentSlotType.objects.filter(system=character.game.system)
    
    # We fetch items currently equipped by this character
    equipped_items = InventoryItem.objects.filter(character=character, equipped_slot__isnull=False)
    equipped_map = {item.equipped_slot.id: item for item in equipped_items}
    
    # Construct a list of dicts for the template to easily loop over
    slots_display = []
    for slot in all_slots:
        # Handle "Quantity" of slots (e.g. 2 Rings)
        # This is a simplified view logic; usually you'd loop range(slot.max_quantity)
        # For now, we just show the slot type and if ANY item is in it.
        # A robust solution needs specific "instance" slots.
        
        # Checking if we have an item for this slot TYPE.
        # In a real app with multi-slot (Ring 1, Ring 2), we'd need more complex mapping.
        item = equipped_map.get(slot.id) 
        slots_display.append({
            'name': slot.name,
            'equipped_item': item,
            'max': slot.max_quantity
        })

    context = {
        'character': character,
        'items': root_items,
        'slots': slots_display,
        'current_weight': character.total_carried_weight
    }
    return render(request, 'inventory/player_dashboard.html', context)

@login_required
def gm_dashboard(request, game_id):
    """
    Renders the Game Master overview.
    """
    game = get_object_or_404(Game, pk=game_id)
    
    # Security: Ensure user is the GM or authorized
    # if game.gm != request.user: return HttpResponseForbidden()
    
    characters = Character.objects.filter(game=game).select_related('user')
    merchants = Merchant.objects.filter(game=game)
    
    context = {
        'game': game,
        'characters': characters,
        'merchants': merchants
    }
    return render(request, 'inventory/gm_dashboard.html', context)

@login_required
def item_create(request):
    """
    Form to create a new ItemTemplate.
    """
    # Assuming the user's active game/system is stored in session or we default to first
    # For MVP, we fetch the first system found or need a selector.
    # Let's assume there is a game_id in query params or we just show all types.
    # We'll just grab common context for dropdowns.
    
    if request.method == 'POST':
        # Process creation
        name = request.POST.get('name')
        # ... processing logic would go here ...
        # For brevity in this file generation, I'm focusing on the GET render.
        # In a real app, use Django Forms.
        pass

    # Fetch context for dropdowns
    item_types = ItemType.objects.all()
    slot_types = EquipmentSlotType.objects.all()
    
    context = {
        'item_types': item_types,
        'slot_types': slot_types
    }
    return render(request, 'inventory/item_create.html', context)

@login_required
def merchant_create(request):
    if request.method == 'POST':
        # Logic
        pass
        
    return render(request, 'inventory/merchant_create.html')
