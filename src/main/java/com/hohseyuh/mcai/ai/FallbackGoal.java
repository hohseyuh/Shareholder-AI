package com.hohseyuh.mcai.ai;

import net.minecraft.entity.ai.goal.Goal;

import java.util.function.BooleanSupplier;

/** Runs another goal only while a condition holds. Used to switch the Java goals off when the Python brain is connected. */
public class FallbackGoal extends Goal {
    private final Goal goal;
    private final BooleanSupplier enabled;

    public FallbackGoal(Goal goal, BooleanSupplier enabled) {
        this.goal = goal;
        this.enabled = enabled;
        this.setControls(goal.getControls());
    }

    @Override
    public boolean canStart() {
        return enabled.getAsBoolean() && goal.canStart();
    }

    @Override
    public boolean shouldContinue() {
        return enabled.getAsBoolean() && goal.shouldContinue();
    }

    @Override
    public boolean canStop() {
        return goal.canStop();
    }

    @Override
    public void start() {
        goal.start();
    }

    @Override
    public void stop() {
        goal.stop();
    }

    @Override
    public boolean shouldRunEveryTick() {
        return goal.shouldRunEveryTick();
    }

    @Override
    public void tick() {
        goal.tick();
    }
}
