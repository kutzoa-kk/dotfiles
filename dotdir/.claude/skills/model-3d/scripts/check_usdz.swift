// 書き出した USDZ を RealityKit で読み込み、iOS から見える姿が期待どおりかを確かめる。
// 使い方: check_usdz フォルダ report.json（外れた項目を標準エラーに書き、あれば 1 で終わる）
import Foundation
import RealityKit

struct Report: Decodable {
    let name: String
    let height: Float
    let bones: [String]
    let moves: [String: Double]
}

let sizeTolerance: Float = 0.01        // 高さに対する割合
let durationTolerance = 1.5 / 30.0     // 秒（およそ1コマ）

@main struct Check {
    @MainActor static func main() async {
        do {
            let problems = try await check()
            problems.forEach { complain("失敗：" + $0) }
            exit(problems.isEmpty ? 0 : 1)
        } catch {
            complain("失敗：RealityKit で読み込めません：\(error)")
            exit(1)
        }
    }

    static func complain(_ text: String) {
        FileHandle.standardError.write(Data((text + "\n").utf8))
    }

    @MainActor static func check() async throws -> [String] {
        let folder = URL(fileURLWithPath: CommandLine.arguments[1])
        let data = try Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[2]))
        let report = try JSONDecoder().decode(Report.self, from: data)
        let body = try await Entity(contentsOf: folder.appending(path: "\(report.name).usdz"))
        let joints = jointNames(body)
        var problems = placement(body, height: report.height)
        // RealityKit の骨の名前は「親/子」の形。末尾が元の骨の名前にあたる
        let names = Set(joints.map { $0.split(separator: "/").last.map(String.init) ?? $0 })
        if joints.count != report.bones.count || names != Set(report.bones.map(usdName)) {
            problems.append("本体の骨が元と合いません（\(joints.count) 本／元は \(report.bones.count) 本）")
        }
        for (move, seconds) in report.moves.sorted(by: { $0.key < $1.key }) {
            let entity = try await Entity(contentsOf: folder.appending(path: "\(report.name)-\(move).usdz"))
            if jointNames(entity) != joints { problems.append("\(move) の骨が本体と合いません") }
            guard let clip = entity.availableAnimations.first else {
                problems.append("\(move) に動きが入っていません"); continue
            }
            if abs(clip.definition.duration - seconds) > durationTolerance {
                problems.append(String(format: "%@ の長さが合いません（%.2f秒／元は %.2f秒）", move, clip.definition.duration, seconds))
            }
        }
        return problems
    }

    @MainActor static func placement(_ body: Entity, height: Float) -> [String] {
        let box = body.visualBounds(relativeTo: nil)
        let slack = height * sizeTolerance
        var problems: [String] = []
        if abs(box.extents.y - height) > slack {
            problems.append(String(format: "高さか上向きが合いません（%.3fm／期待 %.3fm）", box.extents.y, height))
        }
        if abs(box.min.y) > slack || abs(box.center.x) > slack || abs(box.center.z) > slack {
            problems.append("足元の中心が原点にありません（\(box.min)〜\(box.max)）")
        }
        return problems
    }

    /// Blender の USD 書き出しは、名前に使えない文字を _ に置き換える
    static func usdName(_ name: String) -> String {
        let safe = String(name.unicodeScalars.map { $0.isASCII && !CharacterSet.alphanumerics.contains($0) ? "_" : Character($0) })
        return safe.first?.isNumber == true ? "_" + safe : safe
    }

    @MainActor static func jointNames(_ entity: Entity) -> [String] {
        if let model = entity as? ModelEntity, !model.jointNames.isEmpty { return model.jointNames }
        for child in entity.children {
            let names = jointNames(child)
            if !names.isEmpty { return names }
        }
        return []
    }
}
