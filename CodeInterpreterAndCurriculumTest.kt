package com.codequest.odyssey

import com.codequest.odyssey.data.security.PasswordHasher
import com.codequest.odyssey.domain.curriculum.CurriculumRepository
import com.codequest.odyssey.engine.CodeInterpreter
import org.junit.Assert.*
import org.junit.Test

class CodeInterpreterAndCurriculumTest {

    @Test
    fun allTenCMissionsValidateSuccessfully() {
        assertEquals(10, CurriculumRepository.levels.size)
        for (level in CurriculumRepository.levels) {
            val outcome = CurriculumRepository.validateMission(
                code = level.mission.solutionCode,
                mission = level.mission
            )
            assertTrue(
                "Level ${level.levelNumber} mission failed: ${outcome.feedback}",
                outcome.passed
            )
        }
    }

    @Test
    fun allSampleCExercisesValidateSuccessfully() {
        for (sample in CurriculumRepository.sampleExercises) {
            val outcome = CurriculumRepository.validateSample(sample.starterCode, sample)
            assertTrue("Sample ${sample.id} failed: ${outcome.feedback}", outcome.passed)
        }
    }

    @Test
    fun cPointersAndStructsExecuteAccurately() {
        val code = """
            #include <stdio.h>
            struct Core { int id; int power; };
            void boost(struct Core *c, int add) {
                c->power += add;
            }
            int main() {
                struct Core c = {5, 100};
                boost(&c, 75);
                printf("%d:%d\n", c.id, c.power);
                return 0;
            }
        """.trimIndent()
        val result = CodeInterpreter.run(code)
        assertTrue(result.errorMessage ?: "", result.success)
        assertEquals(listOf("5:175"), result.outputLines)
    }

    @Test
    fun syntaxErrorReportsCorrectLine() {
        val code = """
            int x = 10;
            int main() {
                printf("unterminated);
                return 0;
            }
        """.trimIndent()
        val result = CodeInterpreter.run(code)
        assertFalse(result.success)
        assertNotNull(result.errorMessage)
        assertEquals(3, result.errorLine)
    }

    @Test
    fun infiniteLoopProtectionHaltsSafely() {
        val code = """
            #include <stdio.h>
            int main() {
                int i = 0;
                while (i >= 0) {
                    i++;
                }
                return 0;
            }
        """.trimIndent()
        val result = CodeInterpreter.run(code)
        assertFalse(result.success)
        assertTrue(result.errorMessage?.contains("infinite loop", ignoreCase = true) == true)
    }

    @Test
    fun passwordHashingVerifiesCorrectly() {
        val salt = PasswordHasher.generateSalt()
        val hash = PasswordHasher.hashPassword("cyra2026", salt)
        assertTrue(PasswordHasher.verifyPassword("cyra2026", salt, hash))
        assertFalse(PasswordHasher.verifyPassword("wrong", salt, hash))
    }
}
