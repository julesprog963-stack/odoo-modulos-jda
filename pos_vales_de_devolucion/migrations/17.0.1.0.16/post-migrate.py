def migrate(cr, version):
    cr.execute("""
        UPDATE pos_refund_voucher SET amount_used = amount WHERE state = 'redeemed'
    """)
