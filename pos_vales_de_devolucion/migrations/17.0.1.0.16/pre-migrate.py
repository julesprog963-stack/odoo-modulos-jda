def migrate(cr, version):
    cr.execute("""
        ALTER TABLE pos_order
        DROP CONSTRAINT IF EXISTS pos_order_redeemed_refund_voucher_unique
    """)
