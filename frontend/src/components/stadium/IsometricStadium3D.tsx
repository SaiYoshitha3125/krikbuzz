import { useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { Html, OrbitControls } from "@react-three/drei";
import * as THREE from "three";
import type { BallEvent, Innings } from "../../types/match";

interface StadiumProps {
  latestBall: BallEvent | null;
  currentInnings: Innings | null;
  teamAShort: string;
  teamBShort: string;
}

type AnimKind = "idle" | "six" | "four" | "wicket" | "run" | "dot";

function InstancedCrowd({ celebration }: { celebration: number }) {
  const meshRef = useRef<THREE.InstancedMesh>(null);
  const count = 540;

  const { matrices, colors, basePositions } = useMemo(() => {
    const mats: THREE.Matrix4[] = [];
    const cols: THREE.Color[] = [];
    const bases: Array<{ x: number; y: number; z: number; phase: number; tier: number }> = [];
    const dummy = new THREE.Object3D();
    const palette = [
      new THREE.Color("#10b981"),
      new THREE.Color("#38bdf8"),
      new THREE.Color("#facc15"),
      new THREE.Color("#e2e8f0"),
      new THREE.Color("#a3e635"),
    ];

    for (let i = 0; i < count; i++) {
      const tier = i % 3;
      const angle = (i / count) * Math.PI * 2 + tier * 0.08;
      const rx = 25.5 + tier * 2.3;
      const rz = 21.5 + tier * 2.1;
      const x = Math.cos(angle) * rx;
      const z = Math.sin(angle) * rz;
      const y = 2.0 + tier * 1.45;

      dummy.position.set(x, y, z);
      dummy.lookAt(0, y, 0);
      dummy.updateMatrix();
      mats.push(dummy.matrix.clone());
      cols.push(palette[i % palette.length]);
      bases.push({ x, y, z, phase: (i * 0.37) % (Math.PI * 2), tier });
    }
    return { matrices: mats, colors: cols, basePositions: bases };
  }, []);

  useEffect(() => {
    const mesh = meshRef.current;
    if (!mesh) return;
    for (let i = 0; i < count; i++) {
      mesh.setMatrixAt(i, matrices[i]);
      mesh.setColorAt(i, colors[i]);
    }
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
  }, [matrices, colors]);

  const dummy = useMemo(() => new THREE.Object3D(), []);

  useFrame(({ clock }) => {
    const mesh = meshRef.current;
    if (!mesh) return;
    const t = clock.getElapsedTime();
    const amp = celebration > 0 ? 0.32 * celebration : 0.04;
    const speed = celebration > 0 ? 9.0 : 2.2;

    for (let i = 0; i < count; i++) {
      const b = basePositions[i];
      const dy = Math.abs(Math.sin(t * speed + b.phase)) * amp;
      dummy.position.set(b.x, b.y + dy, b.z);
      dummy.lookAt(0, b.y + dy, 0);
      dummy.updateMatrix();
      mesh.setMatrixAt(i, dummy.matrix);
    }
    mesh.instanceMatrix.needsUpdate = true;
  });

  return (
    <instancedMesh ref={meshRef} args={[undefined, undefined, count]}>
      <boxGeometry args={[0.42, 0.72, 0.42]} />
      <meshStandardMaterial roughness={0.65} />
    </instancedMesh>
  );
}

function FloodlightTower({
  position,
  alertRed,
}: {
  position: [number, number, number];
  alertRed: boolean;
}) {
  return (
    <group position={position}>
      <mesh position={[0, 7, 0]}>
        <cylinderGeometry args={[0.28, 0.45, 14, 8]} />
        <meshStandardMaterial color="#334155" metalness={0.7} roughness={0.3} />
      </mesh>
      <mesh position={[0, 14.3, 0]} rotation={[0.35, 0, 0]}>
        <boxGeometry args={[3.4, 1.4, 0.5]} />
        <meshStandardMaterial
          color={alertRed ? "#ef4444" : "#f8fafc"}
          emissive={alertRed ? "#dc2626" : "#d9f99d"}
          emissiveIntensity={alertRed ? 2.2 : 1.5}
        />
      </mesh>
    </group>
  );
}

function StadiumScene({ latestBall, currentInnings, teamAShort, teamBShort }: StadiumProps) {
  const ballRef = useRef<THREE.Mesh>(null);
  const bowlerRef = useRef<THREE.Group>(null);
  const strikerRef = useRef<THREE.Group>(null);
  const nonStrikerRef = useRef<THREE.Group>(null);
  const stumpsRef = useRef<THREE.Group>(null);

  const [animState, setAnimState] = useState<{
    kind: AnimKind;
    startTime: number;
    angle: number;
  }>({ kind: "idle", startTime: 0, angle: 0.6 });

  useEffect(() => {
    if (!latestBall) return;
    let kind: AnimKind = "dot";
    if (latestBall.is_wicket) kind = "wicket";
    else if (latestBall.is_six) kind = "six";
    else if (latestBall.is_four) kind = "four";
    else if (latestBall.runs_batter > 0 || latestBall.runs_extras > 0) kind = "run";

    const angle = ((latestBall.seq * 1.37) % (Math.PI * 1.6)) - Math.PI * 0.8;
    setAnimState({ kind, startTime: performance.now() / 1000, angle });
  }, [latestBall]);

  const celebration = useMemo(() => {
    if (animState.kind === "six") return 1.0;
    if (animState.kind === "four" || animState.kind === "wicket") return 0.7;
    return 0;
  }, [animState.kind]);

  const fielders = useMemo(
    () => [
      [8, -6],
      [-9, -5],
      [13, 3],
      [-13, 4],
      [6, 11],
      [-7, 11],
      [16, -9],
      [-16, -8],
      [0, -15],
    ],
    []
  );

  useFrame(({ clock }) => {
    const now = performance.now() / 1000;
    const elapsed = now - animState.startTime;
    const t = Math.min(elapsed / 2.2, 1);

    // Bowler run-up
    if (bowlerRef.current) {
      if (elapsed < 0.55) {
        const p = elapsed / 0.55;
        bowlerRef.current.position.set(0.4, 0.55, -8.5 + p * 3.8);
      } else {
        bowlerRef.current.position.set(0.4, 0.55, -4.7);
      }
    }

    // Ball trajectory
    if (ballRef.current) {
      if (animState.kind === "idle" || elapsed > 2.3) {
        ballRef.current.position.set(0, 0.35, 3.8);
      } else if (elapsed < 0.55) {
        // Bowling to batsman
        const p = elapsed / 0.55;
        const z = -4.5 + p * 8.3;
        const y = 0.8 - Math.sin(p * Math.PI) * 0.55;
        ballRef.current.position.set(0, Math.max(0.18, y), z);
      } else {
        const hitP = Math.min((elapsed - 0.55) / 1.5, 1);
        const dirX = Math.sin(animState.angle);
        const dirZ = -Math.cos(animState.angle);

        if (animState.kind === "six") {
          const dist = hitP * 26;
          const arcY = 0.4 + Math.sin(hitP * Math.PI) * 9.5;
          ballRef.current.position.set(dirX * dist, arcY, 3.8 + dirZ * dist);
        } else if (animState.kind === "four") {
          const dist = hitP * 21;
          ballRef.current.position.set(dirX * dist, 0.25 + Math.abs(Math.sin(hitP * 8)) * 0.35, 3.8 + dirZ * dist);
        } else if (animState.kind === "run") {
          const dist = hitP * 11;
          ballRef.current.position.set(dirX * dist, 0.25, 3.8 + dirZ * dist);
        } else if (animState.kind === "wicket") {
          ballRef.current.position.set(0.2 * hitP, 0.65, 4.3 + hitP * 0.8);
        } else {
          ballRef.current.position.set(0.3 * hitP, 0.22, 3.8 - hitP * 1.2);
        }
      }
    }

    // Running between wickets
    if (strikerRef.current && nonStrikerRef.current) {
      if (animState.kind === "run" && elapsed > 0.6 && elapsed < 2.0) {
        const runP = (elapsed - 0.6) / 1.4;
        const zA = 3.8 - Math.sin(runP * Math.PI) * 7.2;
        const zB = -3.8 + Math.sin(runP * Math.PI) * 7.2;
        strikerRef.current.position.set(-0.55, 0.55, zA);
        nonStrikerRef.current.position.set(0.55, 0.55, zB);
      } else {
        strikerRef.current.position.set(-0.35, 0.55, 3.8);
        nonStrikerRef.current.position.set(0.55, 0.55, -3.8);
      }
    }

    // Wicket shatter tilt
    if (stumpsRef.current) {
      if (animState.kind === "wicket" && elapsed > 0.5 && elapsed < 2.4) {
        stumpsRef.current.rotation.x = 0.55;
        stumpsRef.current.rotation.z = Math.sin(clock.getElapsedTime() * 20) * 0.15;
      } else {
        stumpsRef.current.rotation.set(0, 0, 0);
      }
    }
  });

  const isWicketAlert = animState.kind === "wicket";

  return (
    <>
      <ambientLight intensity={0.55} />
      <directionalLight
        position={[22, 34, 18]}
        intensity={1.35}
        castShadow
        shadow-mapSize-width={1024}
        shadow-mapSize-height={1024}
      />
      <pointLight
        position={[0, 14, 0]}
        intensity={isWicketAlert ? 2.4 : 1.1}
        color={isWicketAlert ? "#ef4444" : "#a3e635"}
      />

      {/* Outer stadium dark base */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.25, 0]} receiveShadow>
        <circleGeometry args={[38, 64]} />
        <meshStandardMaterial color="#090f1d" roughness={0.9} />
      </mesh>

      {/* Lush emerald outfield oval */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} scale={[1.18, 1, 1]} receiveShadow>
        <circleGeometry args={[20.5, 64]} />
        <meshStandardMaterial color="#0f6b47" roughness={0.85} />
      </mesh>

      {/* Inner mown ring */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.01, 0]} scale={[1.18, 1, 1]}>
        <ringGeometry args={[11, 15.5, 64]} />
        <meshStandardMaterial color="#127a52" roughness={0.85} />
      </mesh>

      {/* 30-yard circle */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.02, 0]} scale={[1.15, 1, 1]}>
        <ringGeometry args={[10.4, 10.6, 64]} />
        <meshBasicMaterial color="#cbd5e1" transparent opacity={0.45} />
      </mesh>

      {/* Boundary rope */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.04, 0]} scale={[1.18, 1, 1]}>
        <ringGeometry args={[19.7, 20.0, 64]} />
        <meshBasicMaterial color={animState.kind === "six" || animState.kind === "four" ? "#a3e635" : "#f8fafc"} />
      </mesh>

      {/* Central 22-yard cricket pitch */}
      <mesh position={[0, 0.03, 0]} receiveShadow>
        <boxGeometry args={[2.3, 0.05, 10.2]} />
        <meshStandardMaterial color="#c9a87c" roughness={0.9} />
      </mesh>

      {/* Crease lines */}
      <mesh position={[0, 0.06, 4.1]}>
        <boxGeometry args={[2.3, 0.01, 0.06]} />
        <meshBasicMaterial color="#ffffff" />
      </mesh>
      <mesh position={[0, 0.06, -4.1]}>
        <boxGeometry args={[2.3, 0.01, 0.06]} />
        <meshBasicMaterial color="#ffffff" />
      </mesh>

      {/* Striker Stumps */}
      <group ref={stumpsRef} position={[0, 0.06, 4.4]}>
        {[-0.14, 0, 0.14].map((x) => (
          <mesh key={x} position={[x, 0.35, 0]}>
            <cylinderGeometry args={[0.025, 0.025, 0.7, 8]} />
            <meshStandardMaterial color="#fde047" />
          </mesh>
        ))}
      </group>

      {/* Bowler Stumps */}
      <group position={[0, 0.06, -4.4]}>
        {[-0.14, 0, 0.14].map((x) => (
          <mesh key={x} position={[x, 0.35, 0]}>
            <cylinderGeometry args={[0.025, 0.025, 0.7, 8]} />
            <meshStandardMaterial color="#fde047" />
          </mesh>
        ))}
      </group>

      {/* Striker Batsman */}
      <group ref={strikerRef} position={[-0.35, 0.55, 3.8]}>
        <mesh>
          <capsuleGeometry args={[0.22, 0.5, 4, 8]} />
          <meshStandardMaterial color="#38bdf8" />
        </mesh>
        <mesh position={[0.25, -0.1, 0.1]} rotation={[0.4, 0, -0.3]}>
          <boxGeometry args={[0.08, 0.7, 0.14]} />
          <meshStandardMaterial color="#eab308" />
        </mesh>
      </group>

      {/* Non-Striker Batsman */}
      <group ref={nonStrikerRef} position={[0.55, 0.55, -3.8]}>
        <mesh>
          <capsuleGeometry args={[0.22, 0.5, 4, 8]} />
          <meshStandardMaterial color="#38bdf8" />
        </mesh>
      </group>

      {/* Bowler */}
      <group ref={bowlerRef} position={[0.4, 0.55, -4.7]}>
        <mesh>
          <capsuleGeometry args={[0.22, 0.5, 4, 8]} />
          <meshStandardMaterial color="#facc15" />
        </mesh>
      </group>

      {/* Fielders */}
      {fielders.map(([fx, fz], i) => (
        <mesh key={i} position={[fx, 0.5, fz]}>
          <capsuleGeometry args={[0.2, 0.45, 4, 8]} />
          <meshStandardMaterial color="#facc15" />
        </mesh>
      ))}

      {/* Cricket Ball */}
      <mesh ref={ballRef} position={[0, 0.35, 3.8]}>
        <sphereGeometry args={[0.16, 16, 16]} />
        <meshStandardMaterial
          color="#ef4444"
          emissive={animState.kind === "six" ? "#a3e635" : "#dc2626"}
          emissiveIntensity={animState.kind === "six" ? 1.6 : 0.4}
        />
      </mesh>

      {/* Tiered Stadium Bowl */}
      {[0, 1, 2].map((tier) => (
        <mesh
          key={tier}
          rotation={[-Math.PI / 2, 0, 0]}
          position={[0, 1.3 + tier * 1.45, 0]}
          scale={[1.18, 1, 1]}
        >
          <ringGeometry args={[21 + tier * 2.1, 23 + tier * 2.1, 48]} />
          <meshStandardMaterial color={tier % 2 === 0 ? "#162033" : "#1e293b"} side={THREE.DoubleSide} />
        </mesh>
      ))}

      {/* Instanced Animated Crowd */}
      <InstancedCrowd celebration={celebration} />

      {/* Floodlight Towers */}
      <FloodlightTower position={[22, 0, 18]} alertRed={isWicketAlert} />
      <FloodlightTower position={[-22, 0, 18]} alertRed={isWicketAlert} />
      <FloodlightTower position={[22, 0, -18]} alertRed={isWicketAlert} />
      <FloodlightTower position={[-22, 0, -18]} alertRed={isWicketAlert} />

      {/* Integrated 3D Stadium Scoreboard */}
      <group position={[0, 7.5, -24]}>
        <mesh>
          <boxGeometry args={[12, 3.6, 0.5]} />
          <meshStandardMaterial color="#0b1220" metalness={0.5} roughness={0.3} />
        </mesh>
        <Html position={[0, 0, 0.35]} center distanceFactor={28}>
          <div className="pointer-events-none select-none rounded-lg border border-emerald-400/40 bg-[#070b14]/90 px-4 py-2 text-center shadow-xl">
            <div className="text-[10px] font-semibold tracking-widest text-lime-400 uppercase">
              {teamAShort} vs {teamBShort} • LIVE
            </div>
            <div className="font-display text-lg font-bold text-white">
              {currentInnings
                ? `${currentInnings.runs}/${currentInnings.wickets} (${currentInnings.overs_display})`
                : "0/0 (0.0)"}
            </div>
          </div>
        </Html>
      </group>

      <OrbitControls
        enablePan={false}
        minDistance={22}
        maxDistance={46}
        minPolarAngle={Math.PI / 6}
        maxPolarAngle={Math.PI / 2.6}
        autoRotate
        autoRotateSpeed={0.28}
      />
    </>
  );
}

export function IsometricStadium3D(props: StadiumProps) {
  return (
    <Canvas
      shadows
      dpr={[1, 1.5]}
      camera={{ position: [24, 21, 24], fov: 38 }}
      className="h-full w-full"
    >
      <fog attach="fog" args={["#070b14", 42, 85]} />
      <StadiumScene {...props} />
    </Canvas>
  );
}
