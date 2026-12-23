package com.hohseyuh.mcai.ai;

import com.hohseyuh.mcai.entity.custom.SimpleNpcEntity;
import net.minecraft.entity.EntityPose;
import net.minecraft.util.Hand;

/** A short gesture the brain asks for. It plays on top of whatever the NPC is doing. */
public class Emote {
    private final SimpleNpcEntity npc;
    private String kind = "";
    private int ticksLeft = 0;

    public Emote(SimpleNpcEntity npc) {
        this.npc = npc;
    }

    public void start(String kind, int ticks) {
        stop();
        this.kind = kind;
        this.ticksLeft = ticks;
    }

    public void stop() {
        if (ticksLeft > 0 && npc.getPose() == EntityPose.CROUCHING)
            npc.setPose(EntityPose.STANDING);
        ticksLeft = 0;
    }

    public void tick() {
        if (ticksLeft <= 0)
            return;
        switch (kind) {
            case "hop" -> hop();
            case "spin" -> turnTo(npc.getYaw() + 36);
            case "crouch" -> crouch();
            case "swing" -> swing();
            case "shiftSpam" -> shiftSpam();
            case "lookUp" -> npc.getLookControl().lookAt(npc.getX(), npc.getEyeY() + 20, npc.getZ() + 0.1);
            case "shakeHead" -> npc.setHeadYaw(npc.getBodyYaw() + (ticksLeft / 4 % 2 == 0 ? 35 : -35));
            case "dance" -> {
                turnTo(npc.getYaw() + 24);
                crouch();
                swing();
            }
            default -> ticksLeft = 1;
        }
        if (ticksLeft == 1)
            stop();
        else
            ticksLeft--;
    }

    private void hop() {
        if (npc.isOnGround())
            npc.getJumpControl().setActive();
    }

    private void crouch() {
        npc.setPose(ticksLeft / 5 % 2 == 0 ? EntityPose.CROUCHING : EntityPose.STANDING);
    }

    /** Spinning while hammering shift and left click. */
    private void shiftSpam() {
        turnTo(npc.getYaw() + 30);
        npc.setPose(ticksLeft / 2 % 2 == 0 ? EntityPose.CROUCHING : EntityPose.STANDING);
        if (ticksLeft % 4 == 0)
            npc.swingHand(Hand.MAIN_HAND);
    }

    private void swing() {
        if (ticksLeft % 7 == 0)
            npc.swingHand(Hand.MAIN_HAND);
    }

    private void turnTo(float yaw) {
        npc.setYaw(yaw);
        npc.setBodyYaw(yaw);
        npc.setHeadYaw(yaw);
    }
}
