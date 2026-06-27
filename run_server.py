from inventory_system.app import app, init_db_file


if __name__ == "__main__":
    init_db_file()
    app.run(host="0.0.0.0", port=5000, debug=False)
