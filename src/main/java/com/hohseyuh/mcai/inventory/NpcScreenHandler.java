package com.hohseyuh.mcai.inventory;

import com.hohseyuh.mcai.entity.custom.SimpleNpcEntity;
import net.minecraft.component.DataComponentTypes;
import net.minecraft.entity.EquipmentSlot;
import net.minecraft.entity.player.PlayerEntity;
import net.minecraft.entity.player.PlayerInventory;
import net.minecraft.inventory.Inventory;
import net.minecraft.inventory.SimpleInventory;
import net.minecraft.item.ArmorItem;
import net.minecraft.item.ItemStack;
import net.minecraft.item.Items;
import net.minecraft.screen.ScreenHandler;
import net.minecraft.screen.ScreenHandlerType;
import net.minecraft.screen.slot.Slot;
import net.minecraft.text.Text;

/**
 * The NPC's inventory, shown with Minecraft's own 5 row chest screen: armor on top, then the bag, then the hotbar.
 */
public class NpcScreenHandler extends ScreenHandler {
    private static final EquipmentSlot[] ARMOR = { EquipmentSlot.HEAD, EquipmentSlot.CHEST, EquipmentSlot.LEGS,
            EquipmentSlot.FEET };
    private static final int COLUMNS = 9;
    private static final int NPC_SLOTS = 5 * COLUMNS;

    private final SimpleNpcEntity npc;

    public NpcScreenHandler(int syncId, PlayerInventory playerInventory, SimpleNpcEntity npc) {
        super(ScreenHandlerType.GENERIC_9X5, syncId);
        this.npc = npc;
        npc.setMenuOpen(true);

        ItemStack label = new ItemStack(Items.GRAY_STAINED_GLASS_PANE);
        label.set(DataComponentTypes.CUSTOM_NAME, Text.literal("Armor: helmet, chestplate, leggings, boots"));
        for (int column = 0; column < COLUMNS; column++)
            addSlot(column < ARMOR.length ? new ArmorSlot(npc, ARMOR[column]) : new LockedSlot(label));

        NpcInventory inventory = npc.getInventory();
        for (int slot = NpcInventory.HOTBAR_SIZE; slot < NpcInventory.SIZE; slot++)
            addSlot(new Slot(inventory, slot, 0, 0));
        for (int slot = 0; slot < NpcInventory.HOTBAR_SIZE; slot++)
            addSlot(new Slot(inventory, slot, 0, 0));

        for (int slot = 9; slot < 36; slot++)
            addSlot(new Slot(playerInventory, slot, 0, 0));
        for (int slot = 0; slot < 9; slot++)
            addSlot(new Slot(playerInventory, slot, 0, 0));
    }

    /** Shift-click. */
    @Override
    public ItemStack quickMove(PlayerEntity player, int index) {
        Slot slot = slots.get(index);
        if (!slot.hasStack() || !slot.canTakeItems(player))
            return ItemStack.EMPTY;
        ItemStack stack = slot.getStack();
        ItemStack before = stack.copy();
        if (index < NPC_SLOTS) {
            if (!insertItem(stack, NPC_SLOTS, slots.size(), true))
                return ItemStack.EMPTY;
        } else {
            insertItem(stack, 0, ARMOR.length, false);
            ItemStack rest = npc.getInventory().addStack(stack);
            stack.setCount(rest.getCount());
            if (stack.getCount() == before.getCount())
                return ItemStack.EMPTY;
        }
        if (stack.isEmpty())
            slot.setStack(ItemStack.EMPTY);
        else
            slot.markDirty();
        return before;
    }

    @Override
    public boolean canUse(PlayerEntity player) {
        return npc.isAlive() && npc.squaredDistanceTo(player) < 64.0;
    }

    @Override
    public void onClosed(PlayerEntity player) {
        super.onClosed(player);
        npc.setMenuOpen(false);
    }

    private static class ArmorSlot extends Slot {
        private final SimpleNpcEntity npc;
        private final EquipmentSlot type;

        ArmorSlot(SimpleNpcEntity npc, EquipmentSlot type) {
            super(new SimpleInventory(1), 0, 0, 0);
            this.npc = npc;
            this.type = type;
        }

        @Override
        public boolean canInsert(ItemStack stack) {
            return stack.getItem() instanceof ArmorItem armor && armor.getSlotType() == type;
        }

        @Override
        public ItemStack getStack() {
            return npc.getEquippedStack(type);
        }

        @Override
        public void setStackNoCallbacks(ItemStack stack) {
            npc.equipStack(type, stack);
        }

        @Override
        public ItemStack takeStack(int amount) {
            return npc.getEquippedStack(type).split(amount);
        }

        @Override
        public int getMaxItemCount() {
            return 1;
        }
    }

    private static class LockedSlot extends Slot {
        LockedSlot(ItemStack label) {
            super(of(label), 0, 0, 0);
        }

        private static Inventory of(ItemStack label) {
            return new SimpleInventory(label.copy());
        }

        @Override
        public boolean canInsert(ItemStack stack) {
            return false;
        }

        @Override
        public boolean canTakeItems(PlayerEntity player) {
            return false;
        }
    }
}
