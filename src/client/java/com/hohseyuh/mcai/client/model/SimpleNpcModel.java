package com.hohseyuh.mcai.client.model;

import com.hohseyuh.mcai.entity.custom.SimpleNpcEntity;
import net.minecraft.client.model.*;
import net.minecraft.client.render.entity.model.BipedEntityModel;

public class SimpleNpcModel extends BipedEntityModel<SimpleNpcEntity> {
    public SimpleNpcModel(ModelPart root) {
        super(root);
    }

    @Override
    public void setAngles(SimpleNpcEntity npc, float limbAngle, float limbDistance, float animationProgress,
            float headYaw, float headPitch) {
        this.sneaking = npc.isInSneakingPose();
        super.setAngles(npc, limbAngle, limbDistance, animationProgress, headYaw, headPitch);
    }

    public static TexturedModelData getTexturedModelData() {
        ModelData modelData = BipedEntityModel.getModelData(Dilation.NONE, 0f);
        return TexturedModelData.of(modelData, 64, 64);
    }
}
