"""EfficientAT MobileNetV3 (mn10_as, AudioSet pretrained) with a new class head."""
import torch

from efficientat.model import get_model

import paths

WEIGHTS = 'runs/weights/mn10_as_mAP_471.pt'  # relative to OPENROVER_ML_DIR
WEIGHTS_SHA256 = '0bd7dc2443af498c289a2e739f02ebb515d6aa3fd3ab9db539c86123ae368a4e'  # COMPUTED


class LogitsOnly(torch.nn.Module):
    """Core ML wrapper: (1, 1, 128, 500) log-mel in, (1, K) logits out."""

    def __init__(self, net):
        super().__init__()
        self.net = net

    def forward(self, x):
        # Same math as MN._forward_impl without its data-dependent squeeze logic.
        return self.net.classifier(self.net.features(x))


def build(num_classes, width_mult=1.0, pretrained=True):
    net = get_model(num_classes=num_classes, pretrained_name=None, width_mult=width_mult,
                    head_type='mlp', se_dims='c', input_dim_f=128, input_dim_t=500)
    if pretrained:
        state = torch.load(paths.resolve(WEIGHTS), map_location='cpu')
        state = {k: v for k, v in state.items() if not k.startswith('classifier.5.')}
        missing, unexpected = net.load_state_dict(state, strict=False)
        assert set(missing) == {'classifier.5.weight', 'classifier.5.bias'}, missing
        assert not unexpected, unexpected
    return net
