from . import models


def post_init_hook(env):
    advance_product = env.ref("pos_apartados.product_apartado_advance", raise_if_not_found=False)
    apply_product = env.ref("pos_apartados.product_apartado_apply", raise_if_not_found=False)
    apartado_location = env.ref("pos_apartados.stock_location_apartados", raise_if_not_found=False)
    values = {}
    if advance_product:
        values["apartado_advance_product_id"] = advance_product.id
    if apply_product:
        values["apartado_apply_product_id"] = apply_product.id
    if apartado_location:
        values["apartado_location_id"] = apartado_location.id
    if values:
        env["pos.config"].search([]).write(values)
