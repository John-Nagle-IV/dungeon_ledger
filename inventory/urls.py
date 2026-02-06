from django.urls import path
from .views import transactions, management, equipment, currency, interface

app_name = 'inventory'

urlpatterns = [
    # --- HTML Interface Views ---
    path('dashboard/player/<uuid:character_id>/', interface.player_dashboard, name='player_dashboard'),
    path('dashboard/gm/<uuid:game_id>/', interface.gm_dashboard, name='gm_dashboard'),
    path('create/item/', interface.item_create, name='item_create'),
    path('create/merchant/', interface.merchant_create, name='merchant_create'),

    # --- API / Action Endpoints ---
    path('buy/<uuid:character_id>/<uuid:merchant_id>/<uuid:item_id>/<int:quantity>/', transactions.buy_item_from_merchant, name='buy_item'),
    path('sell/<uuid:character_id>/<uuid:merchant_id>/<uuid:item_id>/<int:quantity>/', transactions.sell_item_to_merchant, name='sell_item'),
    
    path('move/<uuid:item_id>/to/character/<uuid:target_character_id>/', management.move_item_to_character, name='move_to_character'),
    path('move/<uuid:item_id>/to/container/<uuid:target_container_id>/', management.move_item_to_container, name='move_to_container'),
    path('consume/<uuid:item_id>/<int:quantity>/', management.consume_item, name='consume_item'),
    path('create/api/', management.create_item, name='create_item_api'), # Renamed to avoid collision
    path('edit/<uuid:item_id>/', management.edit_item, name='edit_item'),
    path('drop/<uuid:item_id>/<int:quantity>/', management.drop_item, name='drop_item'),

    path('equip/<uuid:item_id>/to/<int:slot_id>/', equipment.equip_item, name='equip_item'),
    path('unequip/<uuid:item_id>/', equipment.unequip_item, name='unequip_item'),

    path('transfer/currency/', currency.transfer_currency, name='transfer_currency'),
]
