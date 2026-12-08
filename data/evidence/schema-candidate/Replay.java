import java.nio.file.Files;
import java.nio.file.Path;
import org.vernac.compiler.persistence.MigrationPlanner;
import org.vernac.compiler.persistence.SchemaBuilder;
import org.vernac.compiler.persistence.SchemaHistory;
import org.vernac.compiler.persistence.SchemaModel;
import org.vernac.compiler.pipeline.VernacCompiler;

class Replay {
    public static void main(String[] args) throws Exception {
        Path fixture = Path.of(args[0]);
        Path output = Path.of(args[1]);
        var history = new SchemaHistory(output.resolve("history"), output.resolve("migration"));
        var compiler = new VernacCompiler();
        var planner = new MigrationPlanner();
        var options = MigrationPlanner.Options.safe();
        var empty = SchemaModel.empty();
        var previous = new SchemaBuilder(
                compiler.analyzeProject(fixture.resolve("before/src/main/vernac")), empty).build();
        var initial = planner.plan(empty, previous, options);
        history.append("20261208090000000", "initial_inspection", empty, previous, initial);

        var baseline = history.read();
        var target = new SchemaBuilder(
                compiler.analyzeProject(fixture.resolve("after/src/main/vernac")), baseline).build();
        var next = planner.plan(baseline, target, options);
        if (!next.changed() || !next.sql().contains("ADD COLUMN") || !next.sql().contains("note")
                || next.sql().contains("NOT NULL") || next.sql().contains("DROP")) {
            throw new IllegalStateException("Expected an additive nullable note: " + next.sql());
        }
        history.append("20261208090100000", "add_inspector_note", baseline, target, next);
        if (!history.read().equals(target) || planner.plan(target, target, options).changed()) {
            throw new IllegalStateException("Expected aligned history and no repeated candidate.");
        }
        Files.writeString(output.resolve("schema.json"), target.json());
        Files.writeString(output.resolve("schema.sql"), planner.plan(empty, target, options).sql());
        System.out.println("PASS: optional note candidate generated; history matches; repeat diff is empty.");
    }
}
