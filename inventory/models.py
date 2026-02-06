import uuid
from decimal import Decimal
from django.db import models
from django.conf import settings
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

# ==========================================
# 1. System & Configuration
# ==========================================

class GameSystem(models.Model):
    """
    Defines the ruleset (e.g., "D&D 5e", "Dolmenwood", "Pathfinder").
    This allows the app to handle different units of measurement.
    """
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    
    def __str__(self):
        return self.name


class WeightUnit(models.Model):
    """
    Defines weight units for a system (e.g., lbs, kg, stones, coins).
    One unit per system should be marked as base (ratio_to_base=1.0).
    """
    system = models.ForeignKey(GameSystem, on_delete=models.CASCADE, related_name='weight_units')
    name = models.CharField(max_length=50)
    abbreviation = models.CharField(max_length=10)
    ratio_to_base = models.DecimalField(
        max_digits=12, 
        decimal_places=4, 
        default=1.0, 
        help_text="1 of this unit = X base units. E.g. if Base is lbs, Stone ratio is 14.0"
    )
    is_default_base = models.BooleanField(default=False, help_text="Is this the internal storage unit?")

    def __str__(self):
        return f"{self.name} ({self.system.name})"


class EquipmentSlotType(models.Model):
    """
    Defines available equipment slots for a system.
    e.g., 'Head' (x1), 'Ring' (x2), 'Main Hand' (x1).
    """
    system = models.ForeignKey(GameSystem, on_delete=models.CASCADE, related_name='slot_types')
    name = models.CharField(max_length=50)
    max_quantity = models.IntegerField(default=1, help_text="How many of this slot does a character have?")

    class Meta:
        unique_together = ('system', 'name')
        verbose_name = "Equipment Slot Type"

    def __str__(self):
        return f"{self.name} (Max: {self.max_quantity})"


class ItemType(models.Model):
    """
    Defines specific item categories for a game system.
    e.g., 'Martial Weapon' for D&D, 'Cybernetic Implant' for Cyberpunk.
    """
    system = models.ForeignKey(GameSystem, on_delete=models.CASCADE, related_name='item_types')
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)

    class Meta:
        unique_together = ('system', 'name')
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.system.name})"


class Game(models.Model):
    """
    A specific campaign instance (e.g., 'Tuesday Night Strahd').
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=200)
    system = models.ForeignKey(GameSystem, on_delete=models.PROTECT)
    # Changed: Use settings.AUTH_USER_MODEL instead of User class
    gm = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="games_gm")
    players = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name="games_playing", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.system.name})"


# ==========================================
# 2. Logic Mixins
# ==========================================

class InventoryManagerMixin:
    """
    Logic shared between Characters, Merchants, and Container Items.
    """

    def get_inventory_items(self):
        """
        Must be implemented by the concrete class to return a QuerySet 
        of InventoryItems directly inside this entity.
        """
        raise NotImplementedError("Subclasses must implement get_inventory_items")

    @property
    def total_carried_weight(self):
        """
        Recursively calculates weight.
        """
        items = self.get_inventory_items()
        total = Decimal('0.00')
        for item in items:
            total += item.effective_weight
        return total

    @property
    def total_carried_value(self):
        """
        Calculates total value of items (not including raw currency wallet).
        """
        items = self.get_inventory_items()
        return sum(item.total_cost for item in items)


# ==========================================
# 3. Item Definitions (Templates)
# ==========================================

class ItemTemplate(models.Model):
    """
    The abstract definition of an item.
    """
    system = models.ForeignKey(GameSystem, on_delete=models.CASCADE, related_name='item_templates')
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    
    item_type = models.ForeignKey(
        ItemType, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='templates'
    )

    target_slot = models.ForeignKey(
        EquipmentSlotType,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='compatible_items'
    )
    
    base_weight = models.DecimalField(
        max_digits=10, 
        decimal_places=3, 
        default=0.0
    )
    base_cost = models.DecimalField(
        max_digits=12, 
        decimal_places=2, 
        default=0.0, 
        help_text="Cost in base currency (e.g., Copper)"
    )
    
    is_container = models.BooleanField(default=False)
    max_weight_capacity = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    max_volume_capacity = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    max_quantity_capacity = models.IntegerField(null=True, blank=True)

    def __str__(self):
        return self.name


# ==========================================
# 4. Entities (Characters & Merchants)
# ==========================================

class Character(InventoryManagerMixin, models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # Changed: Use settings.AUTH_USER_MODEL
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="characters")
    game = models.ForeignKey(Game, on_delete=models.CASCADE, related_name="characters")
    name = models.CharField(max_length=200)
    
    strength_score = models.IntegerField(default=10)
    max_carry_weight = models.DecimalField(max_digits=10, decimal_places=3, default=100.0)
    wallet = models.JSONField(default=dict, blank=True)

    def get_inventory_items(self):
        return self.inventory_items.filter(inside_container__isnull=True)

    def __str__(self):
        return f"{self.name} ({self.game.name})"


class Merchant(InventoryManagerMixin, models.Model):
    """
    A store or NPC that trades items.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    game = models.ForeignKey(Game, on_delete=models.CASCADE, related_name="merchants")
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    location = models.CharField(max_length=200, blank=True, help_text="In-game location")

    # Economics
    wallet = models.JSONField(default=dict, blank=True, help_text="Merchant's cash reserves")
    price_markup = models.DecimalField(
        default=1.0, max_digits=5, decimal_places=2, 
        help_text="Multiplier for selling TO players (e.g. 1.5 = 150% base cost)"
    )
    price_markdown = models.DecimalField(
        default=0.5, max_digits=5, decimal_places=2, 
        help_text="Multiplier for buying FROM players (e.g. 0.5 = 50% base cost)"
    )

    def get_inventory_items(self):
        return self.inventory_items.filter(inside_container__isnull=True)

    def __str__(self):
        return f"{self.name} (Merchant)"


# ==========================================
# 5. Inventory & Ledger
# ==========================================

class InventoryItem(InventoryManagerMixin, models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    template = models.ForeignKey(ItemTemplate, on_delete=models.PROTECT)
    
    # Ownership: Mutually Exclusive (Character OR Merchant)
    character = models.ForeignKey(
        Character, on_delete=models.CASCADE, 
        related_name='inventory_items', 
        null=True, blank=True
    )
    merchant = models.ForeignKey(
        Merchant, on_delete=models.CASCADE, 
        related_name='inventory_items', 
        null=True, blank=True
    )
    
    inside_container = models.ForeignKey(
        'self', on_delete=models.CASCADE, 
        null=True, blank=True, related_name='contents'
    )

    quantity = models.IntegerField(default=1)
    
    equipped_slot = models.ForeignKey(
        EquipmentSlotType, on_delete=models.SET_NULL, 
        null=True, blank=True, related_name='equipped_items'
    )
    
    custom_name = models.CharField(max_length=200, blank=True, null=True)
    override_weight = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=['character', 'inside_container']),
            models.Index(fields=['merchant', 'inside_container']),
        ]

    def clean(self):
        # 1. Ownership Integrity
        if self.character and self.merchant:
            raise ValidationError("Item cannot belong to both a Character and a Merchant.")
        if not self.character and not self.merchant:
            raise ValidationError("Item must belong to either a Character or a Merchant.")

        # 2. Self-containment check
        if self.inside_container and self.inside_container == self:
            raise ValidationError("An item cannot contain itself.")
        
        # 3. Equipment Logic
        if self.equipped_slot:
            if not self.character:
                 raise ValidationError("Only Characters can equip items.")
            
            if self.template.target_slot != self.equipped_slot:
                raise ValidationError(f"{self.name} cannot be equipped in {self.equipped_slot.name} slot.")

            # Check quantity limits
            existing_count = InventoryItem.objects.filter(
                character=self.character,
                equipped_slot=self.equipped_slot
            ).exclude(pk=self.id).count()

            if existing_count >= self.equipped_slot.max_quantity:
                raise ValidationError(f"No {self.equipped_slot.name} slots available.")

    @property
    def name(self):
        return self.custom_name or self.template.name

    @property
    def unit_weight(self):
        return self.override_weight if self.override_weight is not None else self.template.base_weight

    @property
    def effective_weight(self):
        self_weight = self.unit_weight * self.quantity
        contents_weight = Decimal('0.00')
        if self.template.is_container:
            contents_weight = self.total_carried_weight
        return self_weight + contents_weight

    @property
    def total_cost(self):
        return self.template.base_cost * self.quantity

    def get_inventory_items(self):
        if self.template.is_container:
            return self.contents.all()
        return InventoryItem.objects.none()

    def __str__(self):
        owner = self.character.name if self.character else self.merchant.name
        return f"{self.quantity}x {self.name} ({owner})"


class Transaction(models.Model):
    """
    Ledger for buying/selling/trading.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    game = models.ForeignKey(Game, on_delete=models.CASCADE)
    timestamp = models.DateTimeField(auto_now_add=True)
    
    # Participants
    character = models.ForeignKey(Character, on_delete=models.CASCADE, related_name='transactions')
    merchant = models.ForeignKey(Merchant, on_delete=models.CASCADE, related_name='transactions', null=True, blank=True)
    
    TRANSACTION_TYPES = [
        ('buy', 'Buy from Merchant'),
        ('sell', 'Sell to Merchant'),
    ]
    transaction_type = models.CharField(max_length=10, choices=TRANSACTION_TYPES)
    
    # Snapshot of totals
    total_value_exchanged = models.DecimalField(
        max_digits=12, decimal_places=2, 
        help_text="Total value in base currency (e.g. Copper) at time of transaction"
    )

    def __str__(self):
        return f"{self.transaction_type} - {self.timestamp.strftime('%Y-%m-%d %H:%M')}"


class TransactionLineItem(models.Model):
    """
    Specific items moved during a transaction.
    """
    transaction = models.ForeignKey(Transaction, on_delete=models.CASCADE, related_name='items')
    item_template = models.ForeignKey(ItemTemplate, on_delete=models.SET_NULL, null=True)
    item_name_snapshot = models.CharField(max_length=200, help_text="Name at time of sale")
    quantity = models.IntegerField()
    price_per_unit = models.DecimalField(
        max_digits=12, decimal_places=2, 
        help_text="Actual price paid/received per unit in base currency"
    )

    def __str__(self):
        return f"{self.quantity}x {self.item_name_snapshot}"
