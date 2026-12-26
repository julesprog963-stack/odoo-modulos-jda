from . import controllers
from . import models
from . import wizards


def post_init_hook(env):
    product = env.ref("pos_encargos.product_encargo_payment", raise_if_not_found=False)
    if product:
        env["pos.config"].search([]).write({"encargo_payment_product_id": product.id})
