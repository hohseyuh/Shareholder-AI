package com.hohseyuh.mcai.inventory;

import net.minecraft.inventory.SimpleInventory;
import net.minecraft.item.ItemStack;
import net.minecraft.item.Items;
import net.minecraft.item.MaceItem;
import net.minecraft.item.SwordItem;
import net.minecraft.item.ToolItem;

/** Laid out like a player's: slots 0-8 are the hotbar, 9-35 the bag. The selected hotbar slot is the NPC's hand. */
public class NpcInventory extends SimpleInventory {
    public static final int HOTBAR_SIZE = 9;
    public static final int SIZE = 36;

    private int selected = 0;

    public NpcInventory() {
        super(SIZE);
    }

    public int getSelected() {
        return selected;
    }

    public void setSelected(int slot) {
        if (slot >= 0 && slot < HOTBAR_SIZE)
            selected = slot;
    }

    /** Takes a slot in hand. A bag item first moves to a free hotbar slot, or trades places with the held item. */
    public void hold(int slot) {
        if (slot >= HOTBAR_SIZE) {
            int target = freeHotbarSlot();
            ItemStack stack = getStack(slot);
            setStack(slot, getStack(target));
            setStack(target, stack);
            slot = target;
        }
        setSelected(slot);
    }

    /** Takes a new item in hand. Returns what did not fit: the held item, if everything is full. */
    public ItemStack holdNew(ItemStack stack) {
        int target = freeHotbarSlot();
        ItemStack previous = getStack(target);
        setStack(target, stack);
        setSelected(target);
        return addStack(previous);
    }

    private int freeHotbarSlot() {
        if (getStack(selected).isEmpty())
            return selected;
        for (int slot = 0; slot < HOTBAR_SIZE; slot++)
            if (getStack(slot).isEmpty())
                return slot;
        return selected;
    }

    /** Tools, weapons and wind charges go to the hotbar first, everything else to the bag first. */
    @Override
    public ItemStack addStack(ItemStack stack) {
        ItemStack rest = stack.copy();
        for (int slot = 0; slot < SIZE && !rest.isEmpty(); slot++) {
            ItemStack present = getStack(slot);
            if (ItemStack.areItemsAndComponentsEqual(present, rest)) {
                int moved = Math.min(rest.getCount(), present.getMaxCount() - present.getCount());
                present.increment(moved);
                rest.decrement(moved);
            }
        }
        int first = belongsInHotbar(rest) ? 0 : HOTBAR_SIZE;
        for (int i = 0; i < SIZE && !rest.isEmpty(); i++) {
            int slot = (first + i) % SIZE;
            if (getStack(slot).isEmpty())
                setStack(slot, rest.copyAndEmpty());
        }
        markDirty();
        return rest;
    }

    private static boolean belongsInHotbar(ItemStack stack) {
        return stack.getItem() instanceof ToolItem || stack.getItem() instanceof SwordItem
                || stack.getItem() instanceof MaceItem || stack.isOf(Items.WIND_CHARGE);
    }
}
