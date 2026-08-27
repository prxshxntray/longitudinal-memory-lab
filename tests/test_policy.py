from phantom.policy import classify_mime


def test_source_code_and_unknown_are_never_destructive() -> None:
    assert classify_mime("text/x-python").destructive_forgetting_allowed is False
    assert classify_mime("application/octet-stream").destructive_forgetting_allowed is False


def test_images_are_shadow_mode() -> None:
    policy = classify_mime("image/jpeg")
    assert policy.progressive_representation_allowed is True
    assert policy.destructive_forgetting_allowed is False
