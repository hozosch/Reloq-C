// Reusable, VoiceOver-friendly setting controls.
//
// ReLoq C
// Copyright (C) 2026 Karl Eick and ReLoq C contributors
// SPDX-License-Identifier: GPL-3.0-or-later

import SwiftUI
#if os(macOS)
import AppKit
#else
import UIKit
#endif

/// Speaks a short confirmation with VoiceOver.
func announce(_ message: String) {
    #if os(macOS)
    NSAccessibility.post(element: NSApp as Any, notification: .announcementRequested,
                         userInfo: [.announcement: message, .priority: NSAccessibilityPriorityLevel.high.rawValue])
    #else
    UIAccessibility.post(notification: .announcement, argument: message)
    #endif
}

/// A labelled integer with a slider and one-step buttons. VoiceOver reads it
/// as a single adjustable element that changes by one step per swipe.
struct NumberSetting: View {
    let title: String
    @Binding var value: Int
    let range: ClosedRange<Int>
    var step = 1
    var unit = ""

    private var description: String { unit.isEmpty ? "\(value)" : "\(value) \(unit)" }

    private func change(by delta: Int) {
        value = min(max(value + delta, range.lowerBound), range.upperBound)
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text("\(title): \(description)")
            HStack {
                Button { change(by: -step) } label: { Image(systemName: "minus") }
                    .disabled(value <= range.lowerBound)
                Slider(value: Binding(get: { Double(value) },
                                      set: { value = Int($0.rounded()) }),
                       in: Double(range.lowerBound)...Double(range.upperBound),
                       step: Double(step))
                Button { change(by: step) } label: { Image(systemName: "plus") }
                    .disabled(value >= range.upperBound)
            }
            .buttonStyle(.borderless)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(title)
        .accessibilityValue(description)
        .accessibilityAdjustableAction { direction in
            switch direction {
            case .increment: change(by: step)
            case .decrement: change(by: -step)
            @unknown default: break
            }
        }
    }
}

/// A labelled whole-number field, committed when it holds a valid value.
struct IntegerField: View {
    let title: String
    @Binding var value: Int
    let range: ClosedRange<Int>
    @State private var text = ""
    @FocusState private var focused: Bool

    private var valid: Bool {
        guard let number = Int(text) else { return false }
        return range.contains(number)
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            LabeledContent(title) {
                TextField(title, text: $text)
                    .multilineTextAlignment(.trailing)
                    .focused($focused)
                    #if os(iOS)
                    .keyboardType(.numberPad)
                    #endif
                    .onSubmit(commit)
                    .accessibilityLabel(title)
                    .accessibilityHint("\(range.lowerBound) to \(range.upperBound)")
            }
            if !valid {
                Text("Enter a number from \(range.lowerBound) to \(range.upperBound).")
                    .font(.footnote)
                    .foregroundStyle(.red)
            }
        }
        .onAppear { text = "\(value)" }
        .onChange(of: value) { newValue in
            if !focused { text = "\(newValue)" }
        }
        .onChange(of: text) { _ in
            if valid, let number = Int(text), number != value { value = number }
        }
        .onChange(of: focused) { isFocused in
            if !isFocused { commit() }
        }
    }

    private func commit() {
        if !valid { text = "\(value)" }
    }
}
