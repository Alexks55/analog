def sqlite_unicode(sender, connection, **kwargs):
    if connection.vendor == "sqlite":
        connection.connection.create_function(
            "LOWER",
            1,
            lambda value: value.lower() if value is not None else None,
            deterministic=True,
        )
