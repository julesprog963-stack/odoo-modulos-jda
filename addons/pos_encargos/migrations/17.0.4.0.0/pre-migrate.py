def migrate(cr, version):
    if not version:
        return
    cr.execute(
        """
        UPDATE pos_encargo_line
        SET state = 'not_received',
            needs_reorder = TRUE
        WHERE state IN ('held', 'nonconforming')
        """
    )
    cr.execute(
        """
        UPDATE pos_encargo
        SET state = 'not_received'
        WHERE state IN ('held', 'nonconforming')
        """
    )
    cr.execute(
        """
        UPDATE pos_encargo_receipt
        SET outcome = 'accepted'
        WHERE outcome IN ('substitute', 'excess')
        """
    )
    cr.execute(
        """
        UPDATE pos_encargo_receipt
        SET outcome = 'missing'
        WHERE outcome IN ('rejected', 'held')
        """
    )
