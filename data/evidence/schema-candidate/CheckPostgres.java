import java.nio.file.Path;
import java.sql.DriverManager;
import org.flywaydb.core.Flyway;
import org.vernac.maven.SchemaCheckMojo;

class CheckPostgres {
    public static void main(String[] args) throws Exception {
        Path fixture = Path.of(args[0]);
        Path generated = Path.of(args[1]);
        String adminUrl = args[2];
        String user = args[3];
        var goal = new SchemaCheckMojo();
        set(goal, "sourceDirectory", fixture.resolve("after/src/main/vernac").toFile());
        set(goal, "historyDirectory", generated.resolve("history").toFile());
        set(goal, "migrationDirectory", generated.resolve("migration").toFile());
        set(goal, "adminUrl", adminUrl);
        set(goal, "user", user);
        goal.execute();

        String db = "inspection_" + java.util.UUID.randomUUID().toString().replace("-", "");
        String dbUrl = adminUrl.substring(0, adminUrl.lastIndexOf('/') + 1) + db;
        String table = "\"quayside.inspection\".\"Inspection\"";
        try (var admin = DriverManager.getConnection(adminUrl, user, "");
             var command = admin.createStatement()) {
            command.execute("CREATE DATABASE " + db);
            try {
                var oldVersion = Flyway.configure().dataSource(dbUrl, user, "")
                        .locations("filesystem:" + generated.resolve("migration"))
                        .target("20261208090000000").load();
                if (oldVersion.migrate().migrationsExecuted != 1) {
                    throw new IllegalStateException("Expected one baseline migration.");
                }
                try (var conn = DriverManager.getConnection(dbUrl, user, "");
                     var sql = conn.createStatement()) {
                    sql.executeUpdate("INSERT INTO " + table + " VALUES (now(), 0, 0, now(), 0, "
                            + "'00000000-0000-0000-0000-000000000001', 'West quay')");
                }
                var head = Flyway.configure().dataSource(dbUrl, user, "")
                        .locations("filesystem:" + generated.resolve("migration")).load();
                if (head.migrate().migrationsExecuted != 1) {
                    throw new IllegalStateException("Expected one upgrade migration.");
                }
                head.validate();
                try (var conn = DriverManager.getConnection(dbUrl, user, "");
                     var sql = conn.createStatement();
                     var rows = sql.executeQuery("SELECT location, note FROM " + table)) {
                    if (!rows.next() || !"West quay".equals(rows.getString(1))
                            || rows.getString(2) != null || rows.next()) {
                        throw new IllegalStateException("Expected the existing row with a null note.");
                    }
                }
                System.out.println("PASS: baseline migrated, existing row seeded, upgrade migrated and validated; row preserved with null note.");
            } finally {
                command.execute("DROP DATABASE " + db + " WITH (FORCE)");
            }
        }
    }

    private static void set(SchemaCheckMojo goal, String name, Object value) throws Exception {
        Class<?> owner = switch (name) {
            case "adminUrl", "user" -> SchemaCheckMojo.class;
            default -> SchemaCheckMojo.class.getSuperclass();
        };
        var field = owner.getDeclaredField(name);
        field.setAccessible(true);
        field.set(goal, value);
    }
}
