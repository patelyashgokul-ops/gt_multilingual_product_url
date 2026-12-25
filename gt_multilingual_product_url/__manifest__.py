{
    "name": "Multilingual Product URL Manager",
    "version": "20.0.1.0.0",
    "author": "Golok Technology",
    "support": "patelyash.gokul@gmail.com",
    "license": "OPL-1",
    "price": 59.0,
    "currency": "USD",
    "category": "Website/eCommerce",
    "summary": "Reserve localized shop paths for products and eCommerce categories",
    "description": "Backend URL registry with per-site validation and protected path history. "
                   "Storefront URLs remain native.",
    "depends": ["website_sale"],
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "views/localized_url_views.xml",
        "views/target_views.xml",
    ],
    "application": True,
    "installable": True,
    "auto_install": False,
}
