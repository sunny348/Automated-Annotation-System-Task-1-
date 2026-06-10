# utils/ is a pure-utility sub-package.
# Import rule: stdlib + numpy + Pillow only.
# No imports from core/, stages/, rendering/, or config.
#
# Import specific helpers directly:
#   from explainer.utils.cache    import content_hash, cache_path_for
#   from explainer.utils.ffmpeg   import find_ffmpeg, decode_mono, encode_wav
#   from explainer.utils.geometry import union_boxes, scale_box, fit_image
