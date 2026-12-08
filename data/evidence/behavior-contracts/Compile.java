import java.nio.file.Path;
import org.vernac.compiler.pipeline.VernacCompiler;
class Compile {
    public static void main(String[] args) throws Exception {
        new VernacCompiler().compileProject(Path.of(args[0])).writeTo(Path.of(args[1]));
    }
}
